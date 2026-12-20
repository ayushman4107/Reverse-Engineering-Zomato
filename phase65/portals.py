"""Three loopback origins. Each operator-issued link authorizes one identity."""
from contextlib import ExitStack,contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import argparse,json,secrets,sys,webbrowser

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'phase35'))
from resume import saved
from app import USER,Market,MarketServer,Handler,Invalid,Conflict,transaction,act,ADDRESSES,PROFILES

class Denied(Exception):pass

def customer_view(state):
    order=state['order']
    if order:
        step=order.pop('next')
        order['active']=bool(step)
        order['check']=step if step in ('payment','refund') else None
    return state

class Session:
    def __init__(self,market,role,identity):
        self.market,self.role,self.identity=market,role,identity

    @property
    def customer(self):
        return self.market.customer(self.identity)

    @property
    def display(self):return PROFILES[self.identity] if self.identity<4 else f'Guest {self.identity+1:02}'

    def snapshot(self):
        if self.role=='customer':
            state=customer_view(self.customer.snapshot())
            state['name']=self.display
            return state
        return self.queue()

    def lookup(self,cmd):
        if self.role!='customer':raise Denied
        return self.customer.lookup(cmd)

    def queue(self,oid=None,*,assigned_only=False):
        kitchen=self.role=='restaurant'
        scope="d.outlet=? AND t.stage IN ('placed','cooking','ready')" if kitchen else """
          (t.rider=? OR (t.rider IS NULL AND t.stage IN ('cooking','ready')
             AND NOT EXISTS(SELECT 1 FROM orders WHERE rider=?)))"""
        params=[self.identity] if kitchen else [self.identity]*2
        automatic=getattr(self.market.db,'postgres',False)
        if (automatic or assigned_only) and not kitchen:
            scope='t.rider=?'
            params=[self.identity]
        if oid is not None:
            scope+=' AND t.id=?'
            params.append(oid)
        with transaction(self.market.db,False) as c:
            name=c.execute('SELECT name FROM outlets WHERE id=?',(self.identity,)).fetchone()[0] if kitchen else self.identity
            rows=c.execute("""SELECT t.id,t.rev,"""+("EXISTS(SELECT FROM shifts WHERE rider=t.rider AND silent) AS silent,(SELECT json_strip_nulls(json_build_object('minutes',minutes,'samples',samples,'manual',NULLIF(manual,false))) FROM prep_times WHERE oid=t.id AND t.stage='cooking') AS prep," if automatic else "")+"""t.stage,t.rider,t.generation,o.name,d.x,d.y,
                """+('q.snapshot' if kitchen or automatic else 'CASE WHEN t.rider IS NOT NULL THEN q.snapshot END')+""" AS bill,
                EXISTS(SELECT 1 FROM arrivals a WHERE a.oid=t.id AND a.rider=t.rider
                   AND a.generation=t.generation) AS arrived
                FROM orders t JOIN destinations d ON d.quote=t.id JOIN outlets o ON o.id=d.outlet
                JOIN quotes q ON q.id=t.id
                WHERE t.stage IN ('placed','cooking','ready','en_route') AND """+scope+
                " ORDER BY t.rowid",params).fetchall()
            log=None
            if automatic and oid is None:
                column='outlet' if kitchen else 'rider'
                history=c.execute('''SELECT l.oid,l.food,l.portions,o.name,
                    to_char(l.finished AT TIME ZONE 'Asia/Kolkata','DD Mon HH24:MI') AS stamp
                    FROM delivery_log l JOIN outlets o ON o.id=l.outlet WHERE l.'''+column+
                    '=? ORDER BY l.finished DESC LIMIT 10',(self.identity,)).fetchall()
                log=[dict(ref=r['oid'][:8],kitchen=r['name'],portions=r['portions'],time=r['stamp'],
                          **({'food':r['food']} if kitchen else {})) for r in history]
        jobs=[]
        for r in rows:
            stage=r['stage']
            job=dict(id=r['id'],revision=r['rev'],stage=stage,kitchen=r['name'])
            if automatic:
                job['prep']=r['prep']
                job['silent']=bool(r['silent'])
                job['assigned']=bool(r['rider'])
                job['replacement']=r['generation']>1
                if kitchen:job['food']=json.loads(r['bill'])['subtotal']
                if not kitchen:job['assignment']=r['generation']
            if kitchen or automatic or r['rider']:
                bill=json.loads(r['bill'])
                if not kitchen and r['rider']==self.identity and 'checkout' in bill:job['drop']=bill['checkout']['drop']
                job['items']=[f"{i['qty']} \u00d7 {i['label']}"+(' - '+bill['heat'] if 'heat' in bill and i.get('sku')=='main' else '') for i in bill['rows']]
            if kitchen:
                actions={'placed':['accept','refuse'],'cooking':['ready'],'ready':[]}[stage]
            elif not r['rider']:
                actions=['assign']
            else:
                job['destination']=next((k for k,v in ADDRESSES.items() if v==(r['x'],r['y'])),'Local area')
                if stage=='en_route':actions=['deliver']
                elif not r['arrived']:actions=['arrive']
                elif stage=='ready':actions=['pickup']
                else:actions=[]
                if automatic and stage in ('ready','cooking'):actions.append('release')
            jobs.append(dict(job,actions=actions))
        return dict(name=name,jobs=jobs,**({'completed':log} if log is not None else {}))

    def apply(self,cmd):
        result=self.decide(cmd)
        if not getattr(self.market.db,'postgres',False) and cmd['kind'] in ('buy','cancel','check','accept','refuse','ready','assign','arrive','pickup','deliver'):
            # Notify the owner, the affected kitchen and the rider pool.
            # Never publish order numbers through the revision endpoint.
            if self.role=='customer':
                order=result['current']['order']
                customer=self.customer.user
                outlet=order['outlet']
            else:
                with transaction(self.market.db,False) as c:
                    customer,outlet=c.execute('SELECT s.customer,d.outlet FROM sales s JOIN destinations d ON d.quote=s.id WHERE s.id=?',(cmd['order'],)).fetchone()
            token=secrets.token_hex(8)
            for key in (('customer',customer),('restaurant',outlet),('rider',None)):
                self.market.signals[key]=token
        return result

    def decide(self,cmd):
        if type(cmd)!=dict or type(cmd.get('kind'))!=str:raise Invalid('Choose an action')
        kind=cmd['kind']
        if self.role=='customer':
            if kind not in ('rate','edit','address','review','buy','repeat','cancel','withdraw','check'):raise Denied
            result=self.customer.apply(cmd)
            if 'current' in result:
                if kind=='cancel' and result['current']['order']['payment']=='refund_due':
                    self.market.settle(cmd['order'],'refund')
                    result['current']=self.customer.snapshot()
                customer_view(result['current'])
                result['current']['name']=self.display
            return result
        kitchen=self.role=='restaurant'
        allowed=('accept','refuse','ready') if kitchen else ('assign','arrive','pickup','deliver')
        if not kitchen and getattr(self.market.db,'postgres',False):allowed+=('release',)
        if kind not in allowed:
            raise Denied
        oid,rev=cmd.get('order'),cmd.get('revision')
        fields={'order','kind','revision'}
        if kind=='accept' and kitchen and getattr(self.market.db,'postgres',False) and 'minutes' in cmd:
            if type(cmd['minutes'])!=int or cmd['minutes'] not in (10,15,20,30,45):raise Invalid('Invalid prep time')
            fields.add('minutes')
        if (set(cmd)!=fields or type(oid)!=str or len(oid)!=32
            or type(rev)!=int or not 1<=rev<=10**9):raise Invalid('Invalid ticket')
        jobs=self.queue(oid)['jobs']
        if not jobs:raise Denied
        if jobs[0]['revision']!=rev or kind not in jobs[0]['actions']:raise Conflict('Ticket changed. Check the queue.')
        # act checks the revision again inside the write transaction, including competing claims.
        act(self.market.db,oid,f'{self.role}/{self.identity}/{kind}/{rev}',rev,kind,None if kitchen else self.identity,minutes=cmd.get("minutes"))
        if kind=='release':
            self.shift.sharing=None
            self.market.positions.clear(self.identity)
            self.shift.online=self.shift.resuming=False
            self.shift.version=secrets.token_hex(8)
            self.market.signals[self.signal_key]=self.shift.version
        if kind=='refuse':self.market.settle(oid,'refund')
        return dict(current=self.snapshot())

class Portal(Handler):
    @property
    def room(self):
        return self.server.sessions.get(self.headers.get('Authorization'))

    def do_GET(self):
        if not self.valid_host():return
        if self.path in ('/dishes.png','/delhi.json') and self.path in self.server.assets:
            body,mime=self.server.assets[self.path]
            zipped=self.path=='/delhi.json' and 'gzip' in [v.strip() for v in self.headers.get('Accept-Encoding','').split(',')]
            self.send_response(200)
            if self.path=='/delhi.json':self.send_header('Vary','Accept-Encoding')
            if zipped:
                body=self.server.map_gzip
                self.send_header('Content-Encoding','gzip')
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','private, max-age=86400')
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in self.server.assets:return super().do_GET()
        if self.path=='/revision' and self.room:
            session=self.room
            identity=session.identity
            if session.role=='customer':identity=USER if identity==0 else 'market-profile-'+str(identity)
            if session.role=='rider':identity=None
            return self.respond(200,session.market.signals.get((session.role,identity),'0'))
        if self.path!='/state':return self.respond(404,{'error':'Unknown page'})
        if not self.room:return self.respond(403,{'error':'Open your private link'})
        return super().do_GET()

    def do_POST(self):
        if not self.valid_host():return
        if not self.room:return self.respond(403,{'error':'Open your private link'})
        try:super().do_POST()
        except Denied:self.respond(403,{'error':'Action unavailable for this account'})

@contextmanager
def portals(market,directory=None,*,network=None):
    handler=Portal
    if directory is not None:
        from accounts import AccountHandler
        handler=AccountHandler
    links={}
    live=getattr(market.db,'postgres',False)
    if live:
        from live import Signals
        market.signals=getattr(market,'fanout',None) or Signals()
    else:market.signals={}
    with ExitStack() as stack:
        for role,ids in [('customer',range(market.capacity)),('restaurant',(1,2,5)),('rider',('R','R1','R2','R3'))]:
            if getattr(network,'buyer_only',False) and role!='customer':continue
            if network and directory is None:raise ValueError('Accounts required for network mode')
            address=network.address(role) if network else ('127.0.0.1',0)
            reserve=market.signals.limits[role] if live else 0
            handlers=16 if live and role=='customer' else 8
            server=stack.enter_context(MarketServer(address,handler,handlers,stream_slots=reserve))
            server.authority=f'127.0.0.1:{server.server_port}'
            if network:network.configure(server,role)
            server.sessions={}
            if directory is not None:
                server.directory=directory
                server.role=role
                links[role]=getattr(server,'scheme','http')+'://'+server.authority+'/'
            for identity in ids if directory is None else ():
                token=secrets.token_urlsafe(32)
                server.sessions['Bearer '+token]=Session(market,role,identity)
                links[role,identity]='http://'+server.authority+'/#'+token
            files={'/session.js':'session.js'}
            if role=='customer':
                files.update({'/':'../phase66/customer.html','/trip.js':'trip.js','/market.js':'../phase34/market.js',
                    '/shop.css':'../phase66/shop.css','/shop.js':'../phase66/shop.js','/dishes.png':'../phase66/dishes.png'})
            else:
                files.update({'/':role+'.html','/work.js':'work.js','/work.css':'work.css','/view.js':'../phase66/'+role+'.js'})
            if directory is not None:
                files['/app']=files.pop('/')
                files.update({'/':'../phase70/login.html','/login.js':'../phase70/login.js',
                              '/login.css':'../phase70/login.css','/session.js':'../phase70/session.js'})
            server.assets={route:((HERE/path).read_bytes(),{'.png':'image/png','.js':'text/javascript','.css':'text/css','.html':'text/html'}[Path(path).suffix]) for route,path in files.items()}
            if directory is not None:
                if live:
                    if role=='customer':
                        import gzip
                        maps=HERE.parent/'phase86'
                        server.assets['/delhi.json']=((maps/'delhi.json').read_bytes(),'application/json')
                        server.map_gzip=gzip.compress(server.assets['/delhi.json'][0],compresslevel=6,mtime=0)
                        for asset,extra in [('/trip.js','map.js'),('/shop.css','map.css')]:
                            old,mime=server.assets[asset]
                            server.assets[asset]=(old+b'\n'+(maps/extra).read_bytes(),mime)
                    if role!='restaurant':
                        route,file=('/trip.js','progress.js') if role=='customer' else ('/view.js','gps.js')
                        source,mime=server.assets[route]
                        server.assets[route]=(source+b'\n'+(HERE.parent/'phase83'/file).read_bytes(),mime)
                    js,kind=server.assets['/session.js']
                    server.assets['/session.js']=(js+b'\n'+(HERE.parent/'phase80/stream.js').read_bytes(),kind)
                html,mime=server.assets['/']
                server.assets['/']=(html.replace(b'ROLE_ID',role.encode()),mime)
            thread=Thread(target=server.serve_forever,kwargs={'poll_interval':.05},daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
            stack.callback(server.closing.set)
        yield links

def run(market):
    with portals(market) as links:
        with transaction(market.db,False) as db:
            names=dict(db.execute('SELECT id,name FROM outlets'))
        def show(role,key):
            url=links[role,key]
            print(role.title(),names[key] if role=='restaurant' else key,url,flush=True)
            try:webbrowser.open(url,new=2)
            except OSError:pass
        print('Local test console. Keep private. Each link is an account key for this run.')
        show('customer',0)
        print('To open another portal type a code and press Enter.')
        print('  c1 to c64   Customers (c1 is Asha, c2 is Dev)')
        for k in (1,2,5):print('  k'+str(k),'         Restaurant -',names[k])
        print('  r1 to r4    Riders')
        print('  q           Close the market')
        while True:
            code=input('Open > ').strip().lower()
            if code=='q':break
            options={'c'+str(i+1):('customer',i) for i in range(market.capacity)}
            options.update({'k'+str(i):('restaurant',i) for i in (1,2,5)})
            options.update({'r'+str(i+1):('rider',key) for i,key in enumerate(('R','R1','R2','R3'))})
            if code in options:show(*options[code])
            else:print('Choose a listed code.')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--store',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        with ExitStack() as stack:
            if args.check:
                from check_roles import check
                print(check())
            else:
                market=stack.enter_context(saved(args.store,customers=64)) if args.store else Market(Path(stack.enter_context(TemporaryDirectory())),customers=64)
                run(market)
    except (EOFError,KeyboardInterrupt):pass
