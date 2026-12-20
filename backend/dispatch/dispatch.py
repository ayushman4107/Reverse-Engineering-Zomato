"""Match accepted tickets to online partners inside the caller's transaction."""
from backend.dispatch.allocation import assign,dispatch_slack
from backend.orders.orders import change_in_transaction,Conflict

def setup(pg):
    pg.execute("""CREATE TABLE IF NOT EXISTS shifts(
        rider text PRIMARY KEY, online boolean NOT NULL, last_trip bigint NOT NULL DEFAULT 0);
        CREATE SEQUENCE IF NOT EXISTS dispatch_clock;
        ALTER TABLE shifts ADD COLUMN IF NOT EXISTS last_seen timestamptz NOT NULL DEFAULT now();
        ALTER TABLE shifts ADD COLUMN IF NOT EXISTS silent boolean NOT NULL DEFAULT false;
        UPDATE shifts SET online=false,last_seen=now() WHERE online OR NOT silent;
        CREATE INDEX IF NOT EXISTS waiting_pickups ON orders(rowid)
        WHERE stage IN ('cooking','ready') AND rider IS NULL""")

def match(c):
    # Serialize only matchmaking and changes in availability. A locked ticket
    # skipped here is reconsidered by the transaction changing that ticket.
    c.execute('SELECT pg_advisory_xact_lock(7901)')
    free=c.execute("""SELECT rider FROM shifts s WHERE online AND NOT silent AND last_seen>now()-interval '90 seconds'
        AND NOT EXISTS(SELECT 1 FROM orders o WHERE o.rider=s.rider)
        ORDER BY last_trip,rider""").fetchall()
    if not free:return
    free=[row[0] for row in free]
    fixes=c.positions.snapshot()
    waiting=c.execute("""SELECT t.id,t.rev,o.x,o.y,
        CASE WHEN t.stage='ready' THEN 0 ELSE greatest(0,
          p.minutes*60-extract(epoch FROM clock_timestamp()-p.started))::integer END,coalesce(p.samples,0),coalesce(p.manual,false)
        FROM orders t LEFT JOIN prep_times p ON p.oid=t.id
        JOIN destinations d ON d.quote=t.id JOIN outlets o ON o.id=d.outlet WHERE stage IN ('cooking','ready')
        AND rider IS NULL ORDER BY t.rowid LIMIT ? FOR UPDATE OF t SKIP LOCKED""",(len(free),))
    tickets=waiting.fetchall()
    selected=assign(free,fixes,[(x,y,dispatch_slack(sec,n,manual))
        for _,_,x,y,sec,n,manual in tickets])
    for (oid,rev,*_),rider in zip(tickets,selected):
        change_in_transaction(c,f'auto/{oid}/{rev}',oid,rev,'assign',rider)
        c.execute("UPDATE shifts SET last_seen=now(),last_trip=nextval('dispatch_clock') WHERE rider=?",(rider,))

def availability(c,rider,online):
    c.execute('SELECT pg_advisory_xact_lock(7901)')
    if not online and c.execute('SELECT 1 FROM orders WHERE rider=?',(rider,)).fetchone():
        raise Conflict('Complete your active delivery before going offline.')
    c.execute("""INSERT INTO shifts(rider,online) VALUES(?,?)
        ON CONFLICT(rider) DO UPDATE SET online=excluded.online,last_seen=now(),silent=false""",(rider,online))
    if online:match(c)
