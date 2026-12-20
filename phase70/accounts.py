"""Local account directory. Credentials are persistent. Grants expire with the process."""
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from threading import Lock,BoundedSemaphore
from time import monotonic
from weakref import WeakValueDictionary
import hashlib,hmac,json,re,secrets,sqlite3,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase65'))
from portals import Portal,Session,transaction
from app import CustomerMarket
from portals import Denied
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase71'))
import catalog
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase72'))
from shifts import Shift

STAFF={('restaurant',1):'Bowl House',('restaurant',2):'Moon Kitchen',
       ('restaurant',5):'Garden Table',('rider','R'):'Partner 1',('rider','R1'):'Partner 2'}
TTL=8*3600

class Problem(Exception):
    def __init__(self,status,reason):
        self.status=status
        super().__init__(reason)

def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=3,dklen=32,maxmem=64*1024*1024)

class AccountView(Session):
    def __init__(self,directory,row):
        role=row['role']
        identity=json.loads(row['binding']) if role!='customer' else row['id']
        super().__init__(directory.market,role,identity)
        self.name=row['name']
        self.uid=row['id']
        if role=='rider':self.shift=directory.shifts[identity]
        if role=='customer':self.view=directory.customer(self.uid)

    def snapshot(self):
        if self.role=='rider':
            with self.shift.lock:
                data=self.queue(assigned_only=getattr(self.market.db,'postgres',False) or not self.shift.online)
                if not data['jobs']:self.shift.resuming=False
                return dict(data,online=self.shift.online,version=self.shift.version,partner=self.name)
        data=super().snapshot()
        if self.role=='restaurant':data['menu']=catalog.menu(self.market,self.identity)
        return data

    def apply(self,cmd):
        result=super().apply(cmd)
        if self.role=='customer' and cmd['kind'] in ('edit','address','repeat','rate'):
            self.market.signals[self.signal_key]=secrets.token_hex(8)
        return result

    def decide(self,cmd):
        if hasattr(self,'guard'):
            with self.guard(self.uid):return self._decide(cmd)
        return self._decide(cmd)

    def _decide(self,cmd):
        if type(cmd)==dict and cmd.get('kind')=='availability':
            if self.role!='rider':raise Denied
            self.shift.set_online(cmd)
            return dict(current=self.snapshot())
        if self.role=='rider':
            with self.shift.lock:
                if type(cmd)==dict and cmd.get('kind')=='assign' and (getattr(self.market.db,'postgres',False) or not self.shift.online):
                    raise Denied
                return super().decide(cmd)
        if type(cmd)==dict and cmd.get('kind')=='menu':
            if self.role!='restaurant':raise Denied
            catalog.change(self,cmd)
            return dict(current=self.snapshot())
        return super().decide(cmd)

    @property
    def customer(self):return self.view

    @property
    def display(self):return self.name

    @property
    def signal_key(self):
        if self.role=='customer':return ('customer',self.view.user)
        if getattr(self.market.db,'postgres',False):return (self.role,self.identity)
        return (self.role,self.identity if self.role=='restaurant' else None)

@dataclass
class Grant:
    view: AccountView
    expires: float

class Directory:
    def __init__(self,market,clock=monotonic,*,members=None):
        self.members=members
        self.market=market
        self.clock=clock
        self.lock=Lock()
        self.views=WeakValueDictionary()
        self.stripes=[Lock() for _ in range(32)]
        self.grants={}
        self.budget=BoundedSemaphore(2)
        self.attempts=deque()
        if getattr(market.db,'postgres',False):
            with transaction(market.db,False) as c:
                used={(role,json.loads(binding)) for role,binding in c.execute('SELECT role,binding FROM accounts WHERE binding IS NOT NULL')}
        else:
            with transaction(market.db) as c:
                c.execute("""CREATE TABLE IF NOT EXISTS members(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL CHECK(role IN ('customer','restaurant','rider')),
                    login TEXT NOT NULL, name TEXT NOT NULL,
                    salt BLOB NOT NULL, verifier BLOB NOT NULL, binding TEXT,
                    CHECK((role='customer')=(binding IS NULL)),
                    UNIQUE(role,login), UNIQUE(role,binding))""")
                used={(role,json.loads(binding)) for role,binding in c.execute('SELECT role,binding FROM members WHERE binding IS NOT NULL')}
            if members is not None:used=members.attach(market.db)
            catalog.migrate(market.db)
        self.shifts={identity:Shift(market,identity) for role,identity in STAFF if role=='rider'}
        self.invites={key:secrets.token_hex(8) for key in STAFF if key not in used}

    def customer(self,uid):
        # Concurrent sessions for one buyer share a lock and cart, across account sign-ins.
        with self.stripes[uid%len(self.stripes)]:
            view=self.views.get(uid)
            if view is None:
                view=CustomerMarket(self.market,'member-'+str(uid))
                self.views[uid]=view
            return view

    def authenticate(self,role,operation,body):
        register=operation=='register'
        fields={'username','password'}
        if register:
            fields.add('name')
            if role!='customer':fields.add('invite')
        if type(body)!=dict or set(body)!=fields or any(type(v)!=str for v in body.values()):
            raise Problem(400,'Check the account fields.')
        login=body['username'].strip().lower()
        password=body['password']
        if not re.fullmatch(r'[a-z0-9_.-]{3,32}',login) or not 12<=len(password)<=128 or not password.strip():
            raise Problem(400,'Use a 3–32 character username and a 12–128 character passphrase.')
        try:
            for value in body.values():value.encode()
        except UnicodeError:raise Problem(400,'Invalid characters.')
        with self.lock:
            now=self.clock()
            while self.attempts and self.attempts[0]<=now-60:self.attempts.popleft()
            if len(self.attempts)>=40:raise Problem(429,'Too many attempts. Try again in a minute.')
            self.attempts.append(now)
        if not self.budget.acquire(timeout=2):raise Problem(429,'Sign-in is busy. Try again shortly.')
        try:
            if register:
                name=body['name'].strip()
                if not 1<=len(name)<=32 or not name.isprintable():raise Problem(400,'Enter a short display name.')
                binding=None
                if role!='customer':
                    code=body['invite'].strip().lower().encode()
                    with self.lock:
                        key=next((k for k,v in self.invites.items() if k[0]==role and hmac.compare_digest(v.encode(),code)),None)
                    if key is None:raise Problem(403,'Ask the operator for a current invitation for this app.')
                    binding=json.dumps(key[1])
                salt=secrets.token_bytes(16)
                digest=derive(password,salt)
                try:
                    fields=(role,login,name,salt,digest,binding)
                    if self.members is not None:self.members.register(fields)
                    else:
                        with transaction(self.market.db) as c:
                            c.execute('INSERT INTO members(role,login,name,salt,verifier,binding) VALUES(?,?,?,?,?,?)',fields)
                except sqlite3.IntegrityError:raise Problem(409,'That username or invitation is already in use.')
                if binding is not None:
                    with self.lock:self.invites.pop(key,None)
            if self.members is not None:row=self.members.find(role,login)
            else:
                with transaction(self.market.db,False) as c:
                    row=c.execute('SELECT * FROM members WHERE role=? AND login=?',(role,login)).fetchone()
            if not register:
                actual=derive(password,row['salt'] if row else bytes(16))
                if not row or not hmac.compare_digest(actual,row['verifier']):
                    raise Problem(401,'Username or passphrase did not match this app.')
        finally:self.budget.release()
        if self.members is not None:self.members.link(row)
        view=AccountView(self,row)
        token=secrets.token_urlsafe(32)
        with self.lock:
            now=self.clock()
            self.grants={k:g for k,g in self.grants.items() if g.expires>now}
            self.grants['Bearer '+token]=Grant(view,now+TTL)
        return dict(token=token,name=view.name,id=view.uid,role=role,realtime=getattr(self.market.db,'postgres',False))

    def resolve(self,role,auth):
        with self.lock:
            grant=self.grants.get(auth)
            if grant and grant.expires<=self.clock():
                self.grants.pop(auth,None)
                return None
            if grant and grant.view.role==role:return grant.view

    def revoke(self,auth,view,everywhere):
        with self.lock:
            if everywhere:self.grants={k:g for k,g in self.grants.items() if g.view.uid!=view.uid}
            else:self.grants.pop(auth,None)

class AccountHandler(Portal):
    def authorize(self):
        self.principal=self.server.directory.resolve(self.server.role,self.headers.get('Authorization'))
        if not self.principal:
            self.respond(401,{'error':'Sign in again.'})
            return False
        return True

    @property
    def room(self):return self.principal

    def do_GET(self):
        if not self.valid_host():return
        if self.path=='/health':return self.respond(200,{'role':self.server.role})
        if self.path not in self.server.assets and not self.authorize():return
        if self.path=='/events' and getattr(self.room.market.db,'postgres',False):return self.room.market.signals.stream(self)
        if self.path=='/tracking' and hasattr(self.room.market,'positions'):
            from tracking import track
            return track(self)
        if self.path in ('/revision','/updates'):
            room=self.room
            # Capture before reading the snapshot. A concurrent change will
            # still invalidate this token even if it arrives during the read.
            token=(room.shift.signal() if room.role=='rider' else
                   room.market.signals.get(room.signal_key,'0'))
            if self.path=='/revision':return self.respond(200,token)
            if self.headers.get('X-Shop-Version')==token:return self.respond(200,None)
            return self.respond(200,dict(version=token,current=room.snapshot()))
        if self.path=='/me':return self.respond(200,dict(name=self.room.name,id=self.room.uid,role=self.room.role))
        super().do_GET()

    def do_POST(self):
        if not self.valid_host():return
        if not self.correct_origin():
            return self.respond(403,{'error':'Use the local app.'})
        if self.path not in ('/register','/login','/logout','/logout-all','/position','/heartbeat'):
            if self.authorize():super().do_POST()
            return
        if self.headers.get_content_type()!='application/json':return self.respond(415,{'error':'Expected JSON.'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=2048:raise ValueError()
            body=json.loads(self.rfile.read(n))
        except (ValueError,RecursionError):return self.respond(400,{'error':'Invalid input.'})
        if self.path=='/heartbeat':
            if not self.authorize():return
            if self.room.role!='rider' or not getattr(self.room.market.db,'postgres',False):return self.respond(403,{})
            from presence import heartbeat
            heartbeat(self.room)
            return self.respond(200,{'ok':True})
        if self.path=='/position':
            if not self.authorize():return
            if not hasattr(self.room.market,'positions'):return self.respond(404,{})
            from tracking import upload
            return upload(self,body)
        directory=self.server.directory
        if self.path.startswith('/logout'):
            if not self.authorize():return
            if self.room.role=='rider' and hasattr(self.room.market,'positions'):
                with self.room.shift.lock:
                    self.room.shift.sharing=None
                    self.room.market.positions.clear(self.room.identity)
            directory.revoke(self.headers.get('Authorization'),self.room,self.path=='/logout-all')
            return self.respond(200,{'signedOut':True})
        try:result=directory.authenticate(self.server.role,self.path[1:],body)
        except Problem as e:return self.respond(e.status,{'error':str(e)})
        self.respond(200,result)

