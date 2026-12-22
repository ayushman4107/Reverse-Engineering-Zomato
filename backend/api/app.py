"""Local customer simulation. No real payment, delivery or customer identity."""
from pathlib import Path
import argparse
import ssl
import json
import sys
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from threading import Event,Lock,Thread,BoundedSemaphore
from time import monotonic
from http.server import ThreadingHTTPServer

HERE=Path(__file__).resolve().parents[2]/'apps/customer'
from backend.api.server import Handler,Invalid
from backend.checkout.basket import setup,open_cart,current,edit,move,review,buy,Conflict,transaction
from backend.catalog.grouped import search,menus as load_menus
from backend.checkout.repeat_meal import repeat
from backend.recommendations.discovery import suggestions
from backend.checkout.shop import act
from backend.payments.provider import scan,reconcile

ADDRESSES={"Square":(100,100),"Garden":(-550,60),"Hill":(900,900)}
USER="local-learner"
PROFILES=("Asha","Dev","Mira","Ravi")
PROFILE_PATHS=tuple("/" if i==0 else "/demo/"+name.lower()+"/" for i,name in enumerate(PROFILES))

class Market:
    def __init__(self,root,clock=monotonic,*,customers=4):
        if type(customers)!=int or not 4<=customers<=64:raise ValueError('Choose 4 to 64 profiles')
        self.capacity=customers
        self.db,self.bank=setup(root)
        self.user=USER
        self.rider="R"
        self.lock=Lock()
        self._clock_lock=Lock()
        self._profiles=[self]+[None]*(customers-1)
        self._profile_locks=tuple(Lock() for _ in range(customers))
        self.clock=clock
        self.epoch=clock()
        self.elapsed=lambda:int(self.clock()-self.epoch)
        open_cart(self.db,USER)
        with transaction(self.db) as c:
            # SQLite stores the rowid after a non-unique index key. A reverse
            # scan of one customer's entries gives the newest receipts first.
            c.execute("CREATE INDEX IF NOT EXISTS sales_by_customer ON sales(customer)")
            # Keep closed history out of the working queues.
            c.execute("""CREATE INDEX IF NOT EXISTS open_tickets ON orders(stage)
                       WHERE stage IN ('placed','cooking','ready','en_route')""")
            c.execute("""CREATE TABLE IF NOT EXISTS withdrawn_offers(
                     quote TEXT PRIMARY KEY NOT NULL REFERENCES cart_quotes(quote))""")
            c.execute("""CREATE TRIGGER IF NOT EXISTS prevent_withdrawn BEFORE INSERT ON sales
                     WHEN EXISTS(SELECT 1 FROM withdrawn_offers WHERE quote=NEW.id)
                     BEGIN SELECT RAISE(ABORT,'offer withdrawn'); END""")

    def customer(self,slot):
        if type(slot)!=int or slot not in range(self.capacity):
            raise Invalid("Choose a demo customer")
        with self._profile_locks[slot]:
            if self._profiles[slot] is None:
                self._profiles[slot]=CustomerMarket(self,slot)
            return self._profiles[slot]

    def now(self):
        # The persisted high-water mark is shared, even across customer locks.
        with self._clock_lock:return 43200+self.elapsed()

    @staticmethod
    def _orders(c,limit,user=USER):
        return c.execute("""SELECT s.id,s.total,"""+("o.x AS kx,o.y AS ky,d.x AS dx,d.y AS dy,extract(epoch from now()) AS checked,(SELECT greatest(0,minutes*60-extract(epoch from now()-started))::integer FROM prep_times WHERE oid=t.id AND t.stage='cooking') AS remaining,EXISTS(SELECT FROM shifts WHERE rider=t.rider AND silent) AS silent,(SELECT json_strip_nulls(json_build_object('minutes',minutes,'samples',samples,'manual',NULLIF(manual,false))) FROM prep_times WHERE oid=t.id AND t.stage='cooking') AS prep," if getattr(c,'postgres',False) else "")+"""
                 CASE WHEN p.status='void' THEN 'void' ELSE s.payment END AS payment,
                 o.name,o.available AS stock,d.outlet,q.snapshot,f.stars,f.comment,
                 coalesce(t.rev,0) AS rev,t.rider,t.generation,
                 EXISTS(SELECT 1 FROM arrivals a WHERE a.oid=t.id
                   AND a.generation=t.generation AND a.rider=t.rider) AS arrived,
                 coalesce(t.stage,CASE WHEN s.stopped THEN 'cancelled' ELSE 'awaiting_payment' END) AS stage,
                 coalesce((SELECT sum(l.amount) FROM ledger l WHERE l.sale=s.id),0) AS net
                 FROM sales s JOIN quotes q ON q.id=s.id AND q.customer=s.customer
                 JOIN destinations d ON d.quote=s.id JOIN outlets o ON o.id=d.outlet
                 JOIN tasks p ON p.sale=s.id AND p.kind='capture'
                 LEFT JOIN orders t ON t.id=s.id LEFT JOIN meal_reviews f ON f.oid=s.id
                 WHERE s.customer=? ORDER BY s.rowid DESC LIMIT ?""",(user,limit)).fetchall()

    def _summary(self,row):
        if row is None:return None
        order={k:row[k] for k in ('id','total','name','outlet','stage','rev','payment','net','stock')}
        rider=dict(arrival_recorded=bool(row["arrived"])) if row["rider"] else None
        if getattr(self.db,'postgres',False):
            from backend.tracking.arrival_window import estimate
            window=estimate(row,self.db.market.positions)
            if window:order['arrivalWindow']=window
            order['prep']=row['prep']
            order['silent']=bool(row['silent'])
            order['assigned']=bool(row['rider'])
            order['replacement']=(row['generation'] or 0)>1
            if row['stage'] in ('placed','cooking','ready','en_route'):
                from backend.tracking.roads import route
                kitchen=[row['kx'],row['ky']]
                drop=[row['dx'],row['dy']]
                # Only fictional map coordinates. Live positions stay on /tracking.
                order['plan']=dict(kitchen=kitchen,drop=drop,
                    pickup=route(-800,-500,*kitchen,preview=True),
                    delivery=route(*kitchen,*drop,preview=True))
        if row['stars']:order['feedback']=dict(stars=row['stars'],comment=row['comment'])
        order["next"]=self.next_action(order,rider)
        return order

    def _latest(self):
        with transaction(self.db,False) as c:
            rows=self._orders(c,1,self.user)
            return self._summary(rows[0]) if rows else None

    def _state(self):
        t=self.now()
        with transaction(self.db,False) as c:
            cart=current(c,self.user)
            xy=(cart["x"],cart["y"])
            _,ids=search(c,*xy,t)
            menus=c.cache.load(c,ids,load_menus) if hasattr(c,'cache') else load_menus(c,ids)
            selection=c.execute("""SELECT d.sku,d.label,d.price,i.qty FROM cart_items i
                 JOIN carts b ON b.customer=i.customer JOIN dishes d ON d.outlet=b.outlet AND d.sku=i.sku
                 WHERE i.customer=? ORDER BY d.sku""",(self.user,)).fetchall()
            kitchen=c.execute("SELECT name FROM outlets WHERE id=?",(cart["outlet"],)).fetchone() if cart["outlet"] else None
            rows=self._orders(c,10,self.user)
            audience=None
            if getattr(c,'postgres',False) and menus:
                from backend.recommendations.ranking import peers,rank,popular
                audience=peers(c,self.user)
        history=[dict(id=r['id'],total=r['total'],payment=r['payment'],name=r['name'],
                      stage=r['stage'],net=r['net'],bill=json.loads(r['snapshot'])) for r in rows]
        for entry,row in zip(history,rows):
            if row['stars']:entry['feedback']=dict(stars=row['stars'],comment=row['comment'])
        recommendations=suggestions(menus,history)
        if audience is not None:
            recommendations["personal"]=rank(menus,history,audience)
            recommendations["popular"]=popular(menus,audience)
        return dict(address=next(k for k,v in ADDRESSES.items() if v==xy),addresses=list(ADDRESSES),
                    cart=cart,lines=[dict(r) for r in selection],kitchen=kitchen[0] if kitchen else None,
                    menus=menus,order=self._summary(rows[0]) if rows else None,
                    history=history,suggestions=recommendations)

    @staticmethod
    def next_action(order,rider):
        if order["payment"]=="pending":return "payment"
        if order["payment"]=="refund_due":return "refund"
        if order["stage"]=="cooking":
            if not rider:return "assign"
            if not rider["arrival_recorded"]:return "arrive"
            return "ready"
        return {"placed":"accept","ready":"pickup","en_route":"deliver"}.get(order["stage"])

    def settle(self,key,kind):
        # The durable task remains unknown after a timeout. An explicit check resumes it.
        try:reconcile(self.db,self.bank,key,kind)
        except TimeoutError:return

    def snapshot(self):
        with self.lock:return self._state()

    def lookup(self,cmd):
        return self._resolve(cmd,withdraw=False)

    def _withdraw(self,c,key,*,live_at=None):
        c.execute("""INSERT OR IGNORE INTO withdrawn_offers(quote)
                 SELECT b.quote FROM cart_quotes b JOIN quotes q ON q.id=b.quote
                 JOIN carts k ON k.customer=b.customer
                 WHERE b.customer=? AND b.quote=?
                 AND (? IS NULL OR (q.expires>? AND k.revision=b.revision))
                 AND NOT EXISTS(SELECT 1 FROM sales WHERE id=b.quote)""",
                 (self.user,key,live_at,live_at))

    def _resolve(self,cmd,*,withdraw):
        if type(cmd)!=dict or set(cmd)!={"quote"}:
            raise Invalid("Expected one offer number")
        key=cmd["quote"]
        if type(key)!=str or len(key)!=32 or any(ch not in "0123456789abcdef" for ch in key):
            raise Invalid("Invalid offer number")
        with self.lock:
            now=self.now()
            with transaction(self.db,withdraw) as c:
                if withdraw:
                    self._withdraw(c,key)
                row=c.execute("""SELECT EXISTS(SELECT 1 FROM withdrawn_offers WHERE quote=b.quote) AS withdrawn,
                         q.expires,b.revision AS offered,k.revision AS current,
                         s.id,s.total,s.payment,
                         (SELECT coalesce(sum(amount),0) FROM ledger WHERE sale=s.id) AS net
                    FROM cart_quotes b JOIN quotes q ON q.id=b.quote AND q.customer=b.customer
                    JOIN carts k ON k.customer=b.customer
                    LEFT JOIN sales s ON s.id=q.id AND s.customer=b.customer
                    WHERE b.quote=? AND b.customer=?""",(key,self.user)).fetchone()
            result={"quote":key,"outcome":"unknown"}
            if row:
                if row["id"]:
                    result.update(outcome="recorded",total=row["total"],payment=row["payment"],net=row["net"])
                elif row["withdrawn"]:result["outcome"]="withdrawn"
                elif row["expires"]<=now:result["outcome"]="expired"
                elif row["offered"]!=row["current"]:result["outcome"]="superseded"
                else:result["outcome"]="unconfirmed"
            return result

    def apply(self,cmd):
        if type(cmd)!=dict or type(cmd.get("kind"))!=str:raise Invalid("Choose an action")
        kind=cmd["kind"]
        if kind=='rate' and set(cmd)=={'kind','order','stars','comment'}:
            oid,stars,comment=cmd['order'],cmd['stars'],cmd['comment']
            if (type(oid)!=str or len(oid)!=32 or type(stars)!=int or not 1<=stars<=5
                    or type(comment)!=str or len(comment)>240 or not comment.isprintable()):
                raise Invalid('Choose 1 to 5 stars and up to 240 characters.')
            with self.lock:
                with transaction(self.db) as c:
                    valid=c.execute('''SELECT 1 FROM orders t JOIN sales s ON t.id=s.id
                        WHERE t.id=? AND s.customer=? AND s.payment='paid' AND t.stage='delivered' ''',(oid,self.user)).fetchone()
                    if not valid:raise Conflict('Choose one of your delivered meals.')
                    result=c.execute('INSERT INTO meal_reviews VALUES(?,?,?) ON CONFLICT(oid) DO NOTHING',(oid,stars,comment.strip()))
                    if not result.rowcount:raise Conflict('This meal has already been rated.')
                return dict(current=self._state())
        if kind=="withdraw" and set(cmd)=={"kind","quote"}:
            return self._resolve({"quote":cmd["quote"]},withdraw=True)
        allowed={"edit":{"outlet","sku","qty","switch"},"address":{"address"},"review":set(),
                 "repeat":{"order","replace"},"buy":{"quote"},"cancel":{"order"},"advance":{"order"},"check":{"order"}}
        if kind=='review' and 'checkout' in cmd:
            if type(cmd['checkout'])!=dict:raise Invalid('Choose payment and delivery options')
            allowed['review'].add('checkout')
        if kind=='edit' and 'options' in cmd:
            if type(cmd['options'])!=dict:raise Invalid('Choose dish options')
            allowed['edit'].add('options')
        if kind not in allowed or set(cmd)!=allowed[kind]|{"kind","revision"}:
            raise Invalid("Incomplete action")
        revision=cmd["revision"]
        if type(revision)!=int or revision<0 or revision>10**9:raise Invalid("Invalid revision")
        with self.lock:
            t=self.now()
            offer=None
            if kind=="repeat":
                comparison=repeat(self.db,self.user,revision,cmd["order"],t,cmd["replace"])
                return dict(current=self._state(),offer=None,comparison=comparison)
            if kind=="edit":
                if type(cmd["outlet"])!=int or cmd["outlet"] not in (1,2,5):
                    raise Invalid("Unknown kitchen")
                edit(self.db,self.user,revision,cmd["outlet"],cmd["sku"],cmd["qty"],t,switch=cmd["switch"],options=cmd.get("options"))
            elif kind=="address":
                if type(cmd["address"])!=str or cmd["address"] not in ADDRESSES:
                    raise Invalid("Unknown address")
                move(self.db,self.user,revision,*ADDRESSES[cmd["address"]])
            elif kind=="review":
                key,bill=review(self.db,self.user,revision,t,cmd.get("checkout"))
                offer=dict(key=key,bill=bill)
            elif kind=="buy":
                key=cmd["quote"]
                if type(key)!=str or len(key)!=32:raise Invalid("Unknown quote")
                with transaction(self.db,False) as c:
                    owner=c.execute("""SELECT w.quote AS withdrawn FROM cart_quotes b
                              LEFT JOIN withdrawn_offers w ON w.quote=b.quote
                              WHERE b.quote=? AND b.revision=? AND b.customer=?""",
                              (key,revision,self.user)).fetchone()
                    if owner is None:raise Conflict("Review the current basket again")
                    if owner["withdrawn"]:raise Conflict("offer withdrawn")
                    rows=self._orders(c,1,self.user)
                    recent=self._summary(rows[0]) if rows else None
                try:
                    if recent and recent["id"]!=key and recent["next"]:
                        raise Conflict("Finish the current demo order first")
                    buy(self.db,self.user,"checkout/"+key,key,t)
                except Conflict:
                    # Keep this profile locked until the refusal is durable.
                    # Never convert an uncertain provider reply into a withdrawal.
                    with transaction(self.db) as c:self._withdraw(c,key,live_at=t)
                    raise
                self.settle(key,"capture")
            else:
                current=self._latest()
                if not current or current["id"]!=cmd["order"] or current["rev"]!=revision:
                    raise Conflict("This order has changed")
                key=current["id"]
                if kind=="cancel":
                    if current["stage"] not in ("placed","cooking","ready"):raise Conflict("Cancellation closed")
                    act(self.db,key,"customer-stop",revision,"cancel")
                elif current["payment"] in ("pending","refund_due"):
                    self.settle(key,"refund" if current["payment"]=="refund_due" else "capture")
                else:
                    if kind=="check":raise Conflict("Payment already settled")
                    action=current["next"]
                    if action is None:raise Conflict("Trip closed")
                    rider=self.rider if action in ("assign","arrive","pickup","deliver") else None
                    act(self.db,key,"demo/"+str(revision),revision,action,rider)
            return dict(current=self._state(),offer=offer)

class CustomerMarket(Market):
    """A bound view of one store. Created once per additional demo customer."""
    def __init__(self,owner,slot):
        self.db,self.bank=owner.db,owner.bank
        self.user="market-profile-"+str(slot)
        self.rider="R"+str(slot)
        self.lock=Lock()
        self.now=owner.now
        self.customer=owner.customer
        open_cart(self.db,self.user)

class MarketHandler(Handler):
    def route(self):
        self.slot=0
        if self.path.startswith("/demo/"):
            slug,sep,suffix=self.path[6:].partition("/")
            slot=self.server.routes.get(slug)
            if sep and slot is not None:
                self.slot=slot
                self.path="/"+suffix

    @property
    def room(self):
        owner=self.server.room
        return owner.customer(self.slot) if self.slot else owner

    def do_GET(self):
        self.route()
        if self.path=="/options":return self.respond(404,{"error":"Unknown page"})
        super().do_GET()

    def do_POST(self):
        self.route()
        super().do_POST()

class MarketServer(ThreadingHTTPServer):
    # Absorb a small simultaneous burst while the loopback listener accepts sockets.
    request_queue_size=32
    daemon_threads=False

    def __init__(self,address,handler,workers,*,stream_slots=0):
        if type(workers)!=int or not 1<=workers<=32:raise ValueError('Expected 1 to 32 handlers')
        if type(stream_slots)!=int or not 0<=stream_slots<=64:raise ValueError('Invalid stream capacity')
        if stream_slots:self.request_queue_size=512
        self.slots=BoundedSemaphore(workers+stream_slots)
        self.closing=Event()
        super().__init__(address,handler)

    def process_request(self,request,client_address):
        # Wait before starting a thread. At most one accepted socket waits here.
        while not self.closing.is_set():
            if not self.slots.acquire(timeout=0.1):continue
            if self.closing.is_set():
                self.slots.release()
                break
            try:super().process_request(request,client_address)
            except BaseException:
                self.slots.release()
                raise
            return
        self.shutdown_request(request)

    def finish_request(self,request,client_address):
        tls=getattr(self,'tls',None)
        if tls is None:return super().finish_request(request,client_address)
        request.settimeout(8)
        try:
            with tls.wrap_socket(request,server_side=True) as conn:
                super().finish_request(conn,client_address)
        except (ConnectionError,TimeoutError,ssl.SSLError):return

    def process_request_thread(self,request,client_address):
        try:super().process_request_thread(request,client_address)
        finally:self.slots.release()

@contextmanager
def serve(port=0,room=None,*,workers=8,customers=4):
    if room is not None:customers=getattr(room,'capacity',4)
    if type(customers)!=int or not 4<=customers<=64:raise ValueError('Choose 4 to 64 profiles')
    assets={url:((HERE/file).read_bytes(),mime) for url,file,mime in (
        ("/","index.html","text/html"),("/market.css","market.css","text/css"),("/market.js","market.js","text/javascript"))}
    assets["/market.js"]=((HERE/"lab.js").read_bytes()+assets["/market.js"][0],"text/javascript")
    links="".join(f'<a href="{path}" target="_blank" rel="noopener">{name}</a>'
                  for name,path in zip(PROFILES,PROFILE_PATHS))
    routes={path.split('/')[2]:i for i,path in enumerate(PROFILE_PATHS) if i}
    extra=""
    if customers>4:
        guests=[]
        for n in range(5,customers+1):
            slug=f"guest-{n:02}"
            routes[slug]=n-1
            guests.append(f'<a href="/demo/{slug}/" target="_blank" rel="noopener">Guest {n:02}</a>')
        extra='<details id="guests"><summary>More customers</summary><div class="names">'+"".join(guests)+'</div></details>'
    html,mime=assets["/"]
    assets["/"]=(html.replace(b"<!--CUSTOMERS-->",links.encode()).replace(b"<!--GUESTS-->",extra.encode()),mime)
    with TemporaryDirectory() as tmp,MarketServer(("127.0.0.1",port),MarketHandler,workers) as server:
        server.assets=assets
        server.routes=routes
        server.authority="127.0.0.1:"+str(server.server_port)
        server.room=room if room is not None else Market(Path(tmp),customers=customers)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:yield "http://"+server.authority
        finally:
            server.closing.set()
            server.shutdown()
            thread.join()

def launch(url):
    import webbrowser
    try:
        if webbrowser.open(url,new=2):return
    except (OSError,webbrowser.Error):
        pass
    print("Open the printed address in a browser.",flush=True)

def check_demo(url,capacity):
    from urllib.request import urlopen
    with urlopen(url+'/',timeout=8) as reply:
        if b'Tiffin Lane' not in reply.read():raise RuntimeError('Missing market page')
    last=PROFILE_PATHS[-1] if capacity==4 else f'/demo/guest-{capacity:02}/'
    def state(path):
        with urlopen(url+path+'state',timeout=8) as reply:return json.load(reply)
    a,b=state('/'),state(last)
    if a['cart']['customer']==b['cart']['customer'] or a['history'] or b['history']:
        raise RuntimeError('Expected two distinct new customers')
    print("Fresh market checked, profiles 1 and",capacity,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=0)
    parser.add_argument('--customers',type=int,default=4,metavar='4..64')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--open-browser',action='store_true')
    mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    with serve(args.port,customers=args.customers) as url:
        print("Open the fictional lunch market",url,flush=True)
        if args.check:
            check_demo(url,args.customers)
            raise SystemExit(0)
        print("Stop with Ctrl+C to discard the temporary orders.")
        if args.open_browser:launch(url)
        try:Event().wait()
        except KeyboardInterrupt:pass
