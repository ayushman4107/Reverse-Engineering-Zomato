"""Single-authority commerce database for the shared edition."""
from pathlib import Path
from contextlib import contextmanager
from time import time
from threading import Lock
from psycopg import errors,sql
from backend.auth.accounts import Directory
from backend.storage.resume import saved,compare,scan,Market,transaction
from backend.orders.orders import Conflict
from backend.dispatch import dispatch
from backend.events import relay
from backend.storage import menus_cache
from threading import Event
from backend.tracking.geo import Positions

HERE=Path(__file__).resolve().parents[2]/'database/postgres'
TABLES="""outlets dishes dish_edits carts cart_items quotes cart_quotes withdrawn_offers
destinations sales sale_lines tasks ledger receipts operations orders arrivals preparation outbox""".split()

def install(pg,old):
    with transaction(old.db,False) as source,transaction(old.bank,False) as bank:
        pg.execute((HERE/'commerce.sql').read_text(encoding='utf-8-sig'))
        for name in TABLES:
            rows=(bank if name=='operations' else source).execute('SELECT * FROM '+name+' ORDER BY rowid')
            cols=[sql.Identifier(col[0]) for col in rows.description]
            stmt=sql.SQL('INSERT INTO {} ({}) VALUES ({})').format(sql.Identifier(name),
                sql.SQL(',').join(cols),sql.SQL(',').join([sql.Placeholder()]*len(cols)))
            with pg.cursor() as cur:
                cur.executemany(stmt,map(tuple,rows))
                count=cur.rowcount
            if pg.execute('SELECT count(*) n FROM '+name).fetchone()['n']!=count:
                raise ValueError('Incomplete migration of '+name)
            print('Imported',name,count,flush=True)
        for name,key in [('outbox','event'),('dish_edits','id')]:
            pg.execute(f"SELECT setval(pg_get_serial_sequence('{name}','{key}'),coalesce(max({key}),0)+1,false) FROM {name}")
        if pg.execute("""SELECT id FROM outlets WHERE available !=
            (SELECT coalesce(sum(stock*active),0) FROM dishes WHERE outlet=outlets.id)""").fetchone():
            raise ValueError('Availability mismatch')
        pg.execute((HERE/'rules.sql').read_text(encoding='utf-8-sig'))
        pg.execute('INSERT INTO commerce_meta SELECT true,marker,%s FROM shop_link',(old.epoch,))

class Row(tuple):
    def keys(self):return self.names
    def __getitem__(self,key):
        return super().__getitem__(self.names.index(key) if isinstance(key,str) else key)

def rows(cursor):
    names=tuple(col.name for col in cursor.description or ())
    def make(values):
        row=Row(values)
        row.names=names
        return row
    return make

class SQL:
    postgres=in_transaction=True
    def __init__(self,pg,write):
        self.pg,self.write=pg,write
        self.changed=set()
        self.match_needed=False
        self.riders=set()
        self.menu=False
    def statement(self,q):
        # Only internal static statements use this compatibility layer.
        if q.startswith('PRAGMA user_version'):return 'SELECT 8'
        if 'INSERT OR IGNORE INTO' in q:
            q=q.replace('INSERT OR IGNORE INTO','INSERT INTO')+' ON CONFLICT DO NOTHING'
        if self.write and q.strip() in ('SELECT * FROM orders WHERE id=?','SELECT * FROM sales WHERE id=?',
                                       'SELECT * FROM dishes WHERE outlet=? AND sku=?'):
            q+=' FOR UPDATE'
        return (q.replace('? IS NULL','CAST(? AS bigint) IS NULL').replace('?','%s')
                .replace('WHEN s.stopped THEN','WHEN s.stopped=1 THEN')
                .replace('CROSS JOIN outlets o ON','JOIN outlets o ON'))
    def execute(self,q,args=()):
        cur=self.pg.cursor(row_factory=rows)
        if q.lstrip().startswith('UPDATE dishes '):
            # A shopper can select at most three. Notify the menu only if
            # the purchasable quantity changes, or a manager edits a dish.
            delta=q.lstrip().startswith(('UPDATE dishes SET stock=stock-?', 'UPDATE dishes SET stock=stock+?'))
            if delta:
                cur.execute(self.statement(q)+' RETURNING stock',args)
                row=cur.fetchone()
                if row:
                    previous=row[0]+args[0] if 'stock-?' in q else row[0]-args[0]
                    self.menu |= min(previous,row[0])<3
                return cur
            self.menu=True
        return cur.execute(self.statement(q),args or None)
    def executemany(self,q,args):
        cur=self.pg.cursor(row_factory=rows)
        cur.executemany(self.statement(q),args)
        return cur

class Store:
    postgres=True
    def __init__(self,pool):
        self.pool=pool
        self.wake=Event()
    @contextmanager
    def transaction(self,write):
        try:
            with self.pool.connection() as pg:
                if not write:pg.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                c=SQL(pg,write)
                c.positions=self.market.positions
                c.cache=self.market.cache
                yield c
                if c.match_needed:dispatch.match(c)
                queued=write and relay.enqueue(c)
            if queued:self.wake.set()
        except (errors.UniqueViolation,errors.DeadlockDetected,errors.RaiseException) as exc:
            raise Conflict('The shop changed. Refresh and retry.') from exc

class SharedMarket(Market):
    def __init__(self,pool,epoch):
        self.db=self.bank=Store(pool)
        self.db.market=self
        self.signals={}
        self.positions=Positions()
        self.cache=menus_cache.Menus()
        self.capacity=64
        self.epoch=epoch
        self._clock_lock=Lock()
        self.elapsed=lambda:int(time()-epoch)

@contextmanager
def shared(members):
    with members.pool.connection() as pg:
        if not pg.execute("SELECT to_regclass('commerce_meta') AS installed").fetchone()['installed']:
            with saved(Path('/store/shop'),accounts=True) as old:
                Directory(old,members=members)
                install(pg,old)
        from backend.checkout.basket import install_options
        install_options(pg)
        dispatch.setup(pg)
        pg.execute((HERE/'prep.sql').read_text(encoding='utf-8-sig'))
        pg.execute((HERE/'operations.sql').read_text(encoding='utf-8-sig'))
        relay.install(pg)
        menus_cache.install(pg)
        # Keep the tutorial route usable regardless of the simulated time of day.
        pg.execute("UPDATE outlets SET opens=0,closes=1440 WHERE id=1 AND name='Bowl House' AND opens=600 AND closes=840")
        meta=pg.execute("SELECT epoch FROM commerce_meta JOIN shop_link USING(marker)").fetchone()
        if not meta or meta['epoch']>time():raise RuntimeError('Invalid shop identity or time')
        stops=pg.execute("SELECT DISTINCT x,y FROM outlets ORDER BY x,y LIMIT 6").fetchall()
    # Build the small public pickup trees before serving, outside the dispatch lock.
    from backend.tracking.roads import tree
    for stop in stops:tree(stop['x'],stop['y'])
    members.native=True
    market=SharedMarket(members.pool,meta['epoch'])
    compare(market.db,market.bank)
    for _ in range(2):
        if not scan(market.db,market.bank):break
    compare(market.db,market.bank)
    yield market
