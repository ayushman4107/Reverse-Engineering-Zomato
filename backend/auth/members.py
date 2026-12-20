"""PostgreSQL owns credentials. The shop retains only stable keys for order and audit joins."""
from pathlib import Path
import json,secrets
from psycopg import errors,OperationalError
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from backend.auth.accounts import Problem,transaction

class Members:
    def __init__(self):
        password=Path('/run/secrets/db_password').read_text().strip()
        self.pool=ConnectionPool(kwargs=dict(password=password,connect_timeout=5,row_factory=dict_row),
                                 min_size=1,max_size=12,timeout=5,open=False)
    def __enter__(self):
        self.pool.open(wait=True,timeout=20)
        return self
    def __exit__(self,*exc):self.pool.close()

    def attach(self,db):
        self.db=db
        with transaction(db) as c:
            marker=c.execute('SELECT marker FROM lab_identity').fetchone()[0]
            c.execute('CREATE TABLE IF NOT EXISTS pg_link(key TEXT PRIMARY KEY)')
            old=c.execute('SELECT key FROM pg_link').fetchone()
            local={r['id']:(r['role'],r['login'],r['binding']) for r in c.execute('SELECT * FROM members')}
            if not old and local:raise RuntimeError('Local account store must stay separate')
            with self.pool.connection() as pg:
                pg.execute('CREATE TABLE IF NOT EXISTS shop_link(singleton boolean PRIMARY KEY CHECK(singleton),marker text NOT NULL,secret text NOT NULL)')
                row=pg.execute('SELECT * FROM shop_link').fetchone()
                if not row:
                    if old:raise RuntimeError('Missing paired PostgreSQL volume')
                    key=secrets.token_hex(24)
                    pg.execute('INSERT INTO shop_link VALUES(true,%s,%s)',(marker,key))
                else:
                    key=row['secret']
                    if marker!=row['marker'] or (old and old[0]!=key):raise RuntimeError('Shop and identity volumes do not match')
                if not old:c.execute('INSERT INTO pg_link VALUES(?)',(key,))
                pg.execute("""CREATE TABLE IF NOT EXISTS accounts(
                    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    role text NOT NULL CHECK(role IN ('customer','restaurant','rider')),
                    login text NOT NULL,name text NOT NULL,salt bytea NOT NULL,verifier bytea NOT NULL,
                    binding text,reference text UNIQUE NOT NULL,
                    CHECK((role='customer')=(binding IS NULL)),UNIQUE(role,login),UNIQUE(role,binding))""")
                rows=pg.execute('SELECT id,role,binding,reference FROM accounts').fetchall()
                remote={r['id']:(r['role'],r['reference'],r['binding']) for r in rows}
                if any(remote.get(i)!=value for i,value in local.items()):raise RuntimeError('Account mapping mismatch')
                return {(r['role'],json.loads(r['binding'])) for r in rows if r['binding']}

    def register(self,fields):
        try:
            with self.pool.connection() as pg:
                pg.execute('INSERT INTO accounts(role,login,name,salt,verifier,binding,reference) VALUES(%s,%s,%s,%s,%s,%s,%s)',
                           (*fields,secrets.token_hex(16)))
        except errors.UniqueViolation:raise Problem(409,'That username or invitation is already in use.')
        except OperationalError:raise Problem(503,'Account service unavailable. Retry sign-in.')

    def find(self,role,login):
        try:
            with self.pool.connection() as pg:
                return pg.execute('SELECT * FROM accounts WHERE role=%s AND login=%s',(role,login)).fetchone()
        except OperationalError:raise Problem(503,'Account service unavailable. Retry sign-in.')

    def link(self,row):
        if getattr(self,"native",False):return
        # A committed registration can be retried after an interruption without assigning a new ID.
        with transaction(self.db) as c:
            c.execute("""INSERT OR IGNORE INTO members(id,role,login,name,salt,verifier,binding)
                      VALUES(?,?,?,'linked',X'',X'',?)""",(row['id'],row['role'],row['reference'],row['binding']))
            shadow=c.execute('SELECT role,login,binding FROM members WHERE id=?',(row['id'],)).fetchone()
            if not shadow or tuple(shadow)!=(row['role'],row['reference'],row['binding']):
                raise Problem(503,'Account link could not be verified.')

