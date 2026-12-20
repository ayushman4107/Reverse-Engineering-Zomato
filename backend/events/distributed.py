"""Optional two-server experiment. Only the first process owns staff and GPS."""
from contextlib import contextmanager
from hashlib import sha256
from threading import Thread,Event
from collections import OrderedDict
import json,secrets,logging
import redis
from backend.auth.accounts import AccountView,Directory,TTL
from backend.events.live import Signals
from backend.storage.commerce import SharedMarket
from backend.auth.members import Members

def digest(auth):return sha256(auth.encode()).digest()

class SharedDirectory(Directory):
    def __init__(self,market,members,locks):
        super().__init__(market,members=members)
        self.views_by_token=OrderedDict()
        self.locks=locks

    def authenticate(self,role,operation,body):
        result=super().authenticate(role,operation,body)
        if role=='customer':
            auth='Bearer '+result['token']
            with self.lock:self.grants.pop(auth)
            with self.members.pool.connection() as pg:
                pg.execute("DELETE FROM buyer_sessions WHERE expires<=now()")
                pg.execute("""INSERT INTO buyer_sessions VALUES(%s,%s,now()+%s*interval '1 second')""",
                           (digest(auth),result['id'],TTL))
        return result

    def resolve(self,role,auth):
        if role!='customer':return super().resolve(role,auth)
        if not auth or not auth.startswith('Bearer ') or len(auth)>128:return None
        key=digest(auth)
        with self.members.pool.connection() as pg:
            row=pg.execute("""SELECT a.id,a.name,a.role FROM buyer_sessions b JOIN accounts a ON a.id=b.uid
                WHERE b.token=%s AND b.expires>now() AND a.role='customer'""",(key,)).fetchone()
        if not row:return None
        with self.lock:
            view=self.views_by_token.get(key)
            if view is None:
                view=AccountView(self,row)
                view.guard=self.guard
                self.views_by_token[key]=view
                if len(self.views_by_token)>512:self.views_by_token.popitem(last=False)
            self.views_by_token.move_to_end(key)
            return view

    @contextmanager
    def guard(self,uid):
        # Separate pool so a waiting lock cannot exhaust the order pool.
        with self.locks.connection() as pg:
            pg.execute("SELECT pg_advisory_xact_lock(%s)",(-uid,))
            yield

    def revoke(self,auth,view,everywhere):
        if view.role!='customer':return super().revoke(auth,view,everywhere)
        with self.members.pool.connection() as pg:
            if everywhere:pg.execute("DELETE FROM buyer_sessions WHERE uid=%s",(view.uid,))
            else:pg.execute("DELETE FROM buyer_sessions WHERE token=%s",(digest(auth),))

class Fanout(Signals):
    def __init__(self,pool):
        super().__init__()
        self.pool=pool
        self.bus=redis.Redis(host='cache',socket_connect_timeout=.3,socket_timeout=.5)
        self.stop=Event()

    def __setitem__(self,key,value):
        if key[0] not in ('customer','menu'):return super().__setitem__(key,value)
        # One shared revision even when Redis drops a wake-up.
        with self.pool.connection() as pg:
            pg.execute("""INSERT INTO buyer_versions VALUES(%s,%s)
                ON CONFLICT(subject) DO UPDATE SET version=excluded.version""",(key[1] or '*',value))
        super().__setitem__(key,value)
        try:self.bus.publish('shop-refresh',json.dumps([key,value]))
        except redis.RedisError:pass

    def get(self,key,default):
        if key[0]!='customer':return super().get(key,default)
        with self.pool.connection() as pg:
            rows=pg.execute("SELECT * FROM buyer_versions WHERE subject IN (%s,'*')",(key[1],))
            versions={r['subject']:r['version'] for r in rows}
        return versions.get(key[1],default)+':'+versions.get('*','0')

    def receive(self):
        while not self.stop.is_set():
            try:
                with self.bus.pubsub() as sub:
                    sub.subscribe('shop-refresh')
                    while not self.stop.is_set():
                        msg=sub.get_message(ignore_subscribe_messages=True,timeout=.25)
                        if msg:
                            key,value=json.loads(msg['data'])
                            super().__setitem__(tuple(key),value)
            except redis.RedisError:self.stop.wait(1)

@contextmanager
def cluster(members,market):
    with members.pool.connection() as pg:
        pg.execute("""CREATE TABLE IF NOT EXISTS buyer_sessions(
            token bytea PRIMARY KEY,uid bigint REFERENCES accounts,expires timestamptz NOT NULL);
            CREATE INDEX IF NOT EXISTS buyer_expiry ON buyer_sessions(expires);
            CREATE TABLE IF NOT EXISTS buyer_versions(subject text PRIMARY KEY,version text NOT NULL)""")
    with Members() as guards:
        market.fanout=Fanout(members.pool)
        thread=Thread(target=market.fanout.receive,daemon=True)
        thread.start()
        try:yield SharedDirectory(market,members,guards.pool)
        finally:
            market.fanout.stop.set()
            thread.join(3)
            market.fanout.bus.close()

@contextmanager
def replica(members):
    members.native=True
    with members.pool.connection() as pg:
        epoch=pg.execute("SELECT epoch FROM commerce_meta").fetchone()['epoch']
    yield SharedMarket(members.pool,epoch)
