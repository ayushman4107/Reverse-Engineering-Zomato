"""Durable refresh requests for the single shared API process."""
from contextlib import contextmanager
from threading import Thread,Event
from psycopg.types.json import Jsonb
import logging,secrets

def install(pg):
    pg.execute("""CREATE TABLE IF NOT EXISTS refresh_queue(
        event bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        created timestamptz NOT NULL DEFAULT clock_timestamp(),
        targets jsonb NOT NULL CHECK(jsonb_typeof(targets)='array'))""")

def enqueue(c):
    # Only routing keys travel through this queue. The order outbox retains history.
    keys={('rider',r) for r in c.riders}
    if c.menu:keys.add(('menu',None))
    if c.changed:
        for buyer,outlet in c.execute("""SELECT s.customer,d.outlet FROM sales s
            JOIN destinations d ON d.quote=s.id WHERE s.id=ANY(?)""",(list(c.changed),)):
            keys.update([('customer',buyer),('restaurant',outlet)])
    if not keys:return False
    c.pg.execute('INSERT INTO refresh_queue(targets) VALUES(%s)',(Jsonb(list(keys)),))
    return True

def drain(pool,signals):
    with pool.connection() as pg:
        batch=pg.execute("""SELECT event,targets FROM refresh_queue
            ORDER BY event LIMIT 128 FOR UPDATE SKIP LOCKED""").fetchall()
        if not batch:return 0
        keys={tuple(key) for event in batch for key in event['targets']}
        for key in keys:signals[key]=secrets.token_hex(12)
        # Rollback leaves the full batch available. Duplicate hints only refresh state.
        pg.execute('DELETE FROM refresh_queue WHERE event=ANY(%s)',([r['event'] for r in batch],))
        return len(batch)

@contextmanager
def worker(market):
    stop=Event()
    wake=market.db.wake
    def run():
        while not stop.is_set():
            wake.clear()
            try:
                if drain(market.db.pool,market.signals)==128:continue
            except Exception:
                logging.exception('Refresh delivery failed. Retrying pending changes.')
                stop.wait(.5)
                continue
            wake.wait(2)
    thread=Thread(target=run,name='refresh-relay')
    thread.start()
    try:yield
    finally:
        stop.set()
        wake.set()
        thread.join()
