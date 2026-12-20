"""Foreground reachability, independent of location permission."""
import secrets
from backend.orders.orders import transaction,change_in_transaction

EXPIRED="last_seen <= now()-interval '90 seconds' AND NOT silent"

def heartbeat(room):
    with room.shift.lock,transaction(room.market.db) as c:
        rider=room.identity
        row=c.execute("SELECT silent FROM shifts WHERE rider=? FOR UPDATE",(rider,)).fetchone()
        if not row:return
        c.execute("UPDATE shifts SET last_seen=now(),silent=false WHERE rider=?",(rider,))
        if row[0]:
            c.changed.update(x[0] for x in c.execute("SELECT id FROM orders WHERE rider=?",(rider,)).fetchall())

def sweep(directory):
    market=directory.market
    with transaction(market.db,False) as c:
        candidates=c.execute("SELECT rider FROM shifts WHERE "+EXPIRED+
            " AND (online OR EXISTS(SELECT FROM orders WHERE rider=shifts.rider))").fetchall()
    for (rider,) in candidates:
        shift=directory.shifts[rider]
        with shift.lock:
            with transaction(market.db) as c:
                job=c.execute("SELECT id,rev,stage,generation FROM orders WHERE rider=? FOR UPDATE",(rider,)).fetchone()
                c.execute("SELECT pg_advisory_xact_lock(7901)")
                if not c.execute("UPDATE shifts SET online=false,silent=true WHERE rider=? AND "+EXPIRED+
                                 " RETURNING rider",(rider,)).fetchone():continue
                retained=False
                if job:
                    oid,rev,stage,generation=job
                    retained=stage=='en_route' or bool(c.execute(
                        "SELECT 1 FROM arrivals WHERE oid=? AND generation=? AND rider=?",
                        (oid,generation,rider)).fetchone())
                    if retained:c.changed.add(oid)
                    else:change_in_transaction(c,f'timeout/{oid}/{rev}',oid,rev,'release',rider)
                c.riders.add(rider)
            shift.online=False
            shift.resuming=retained
            shift.version=secrets.token_hex(8)
            shift.sharing=None
            market.positions.clear(rider)
            market.signals['rider',rider]=shift.version
