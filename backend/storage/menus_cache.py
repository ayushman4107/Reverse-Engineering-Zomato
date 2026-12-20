"""Public menu snapshots only. Never trust Redis for a purchase."""
from time import monotonic
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
import json,redis,secrets,hmac,hashlib
from redis.backoff import NoBackoff
from redis.retry import Retry

def install(pg):
    # The existing dish trigger updates its outlet on every price or stock edit.
    pg.execute("""ALTER TABLE outlets ADD COLUMN IF NOT EXISTS menu_version bigint NOT NULL DEFAULT 1;
        CREATE OR REPLACE FUNCTION bump_menu() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN NEW.menu_version=OLD.menu_version+1; RETURN NEW; END $$;
        CREATE OR REPLACE TRIGGER menu_revision BEFORE UPDATE ON outlets
        FOR EACH ROW EXECUTE FUNCTION bump_menu()""")

class Menus:
    def __init__(self):
        self.client=redis.Redis(host='cache',socket_timeout=.12,socket_connect_timeout=.12,
            max_connections=12,retry=Retry(NoBackoff(),0))
        self.resume=0
        # A socket timeout does not bound DNS resolution. Cap both the wait
        # and the outstanding work. Workers never hold a database connection.
        self.work=ThreadPoolExecutor(max_workers=8,thread_name_prefix='menu-cache')
        self.slots=BoundedSemaphore(8)
        self.key=secrets.token_bytes(32)
        self.prefix='menus:'+hashlib.sha256(self.key).hexdigest()[:12]+':'

    def sign(self,key,value):
        return hmac.digest(self.key,key.encode()+value,'sha256')

    def attempt(self,operation):
        if monotonic()<self.resume or not self.slots.acquire(False):return None
        try:
            task=self.work.submit(operation)
        except RuntimeError:
            self.slots.release()
            return None
        task.add_done_callback(lambda _:self.slots.release())
        try:return task.result(timeout=.12)
        except (TimeoutError,redis.RedisError):
            self.resume=monotonic()+3
            return None

    def load(self,c,ids,fetch):
        if not ids or monotonic()<self.resume:return fetch(c,ids)
        keys=[f'{self.prefix}{i}:{c.versions[i]}' for i in ids]
        raw=self.attempt(lambda:self.client.mget(keys))
        if raw is None:return fetch(c,ids)
        found={}
        for i,k,v in zip(ids,keys,raw):
            if v and hmac.compare_digest(v[:32],self.sign(k,v[32:])):
                found[i]=json.loads(v[32:])
        missing=[i for i in ids if i not in found]
        if missing:
            rows=fetch(c,missing)
            pipe=self.client.pipeline(transaction=False)
            for row in rows:
                i=row['id']
                found[i]=row
                k=f'{self.prefix}{i}:{c.versions[i]}'
                value=json.dumps(row,separators=(',',':')).encode()
                pipe.set(k,self.sign(k,value)+value,ex=90)
            self.attempt(pipe.execute)
        return [found[i] for i in ids]
