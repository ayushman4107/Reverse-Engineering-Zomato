"""Independent local model. Each DB call owns its connection. Actor labels are simulated."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def transaction(path, write=True):
    if getattr(path,"postgres",False):
        with path.transaction(write) as db:yield db
        return
    db = sqlite3.connect(path, isolation_level=None, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()

def init(path, view):
    with transaction(path) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            for stmt in (Path(__file__).resolve().parents[2]/'database/migrations/001.sql').read_text().split(";"):
                if stmt.strip():
                    db.execute(stmt)
    with transaction(view) as db:
        db.execute("CREATE TABLE IF NOT EXISTS display(oid TEXT PRIMARY KEY,rev INTEGER,snapshot TEXT)")

class Conflict(ValueError):
    pass

def change(path, key, oid, expected, action, rider=None, *, before_commit=None):
    with transaction(path) as db:
        return change_in_transaction(db,key,oid,expected,action,rider,before_commit=before_commit)

def change_in_transaction(db,key,oid,expected,action,rider=None,*,before_commit=None):
    """For a caller composing several changes under the same immediate write lock."""
    if not db.in_transaction:
        raise RuntimeError("Write transaction required")
    payload = json.dumps([oid,expected,action,rider])
    old = db.execute("SELECT payload,snapshot FROM outbox WHERE request=?", (key,)).fetchone()
    if old:
        if old["payload"] != payload:
            raise Conflict("request reused with different details")
        return json.loads(old["snapshot"])
    row = db.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    if expected != (row["rev"] if row else 0):
        raise Conflict("stale version")
    state, active, gen = (row["stage"],row["rider"],row["generation"]) if row else (None,None,0)
    strict=db.execute("PRAGMA user_version").fetchone()[0]>=3
    def at_kitchen():
        return bool(active and db.execute(
            "SELECT 1 FROM arrivals WHERE oid=? AND generation=? AND rider=?",
            (oid,gen,active)).fetchone())
    if rider is not None and action not in ("assign","arrive","pickup","deliver","release"):
        raise Conflict("unexpected rider")
    if action == "place" and state is None:
        state = "placed"
    elif action == "accept" and state == "placed":
        state = "cooking"
    elif action == "refuse" and state == "placed":
        state = "refused"
    elif action == "cancel" and state in ("placed","cooking","ready"):
        state, active = "cancelled", None
    elif action == "ready" and state == "cooking":
        state = "ready"
    elif action=="release" and getattr(db,'postgres',False) and state in ('cooking','ready') and rider and active==rider:
        db.execute("SELECT pg_advisory_xact_lock(7901)")
        db.execute("UPDATE shifts SET online=false WHERE rider=?",(rider,))
        active=None
    elif action == "assign" and state in ("cooking","ready") and rider and rider != active:
        if db.execute("SELECT 1 FROM orders WHERE rider=?", (rider,)).fetchone():
            raise Conflict("rider busy")
        active, gen = rider, gen+1
    elif strict and action == "arrive" and state in ("ready","cooking") and active and rider==active:
        if at_kitchen():
            raise Conflict("arrival already recorded")
        db.execute("INSERT INTO arrivals VALUES(?,?,?,?)",(oid,gen,active,expected+1))
    elif action == "pickup" and state == "ready" and active and rider == active:
        if strict and not at_kitchen():
            raise Conflict("arrival required")
        state = "en_route"
    elif action == "deliver" and state == "en_route" and rider == active:
        state, active = "delivered", None
    else:
        raise Conflict("transition denied")
    rev = expected + 1
    db.execute("""INSERT INTO orders VALUES (?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET rev=excluded.rev,stage=excluded.stage,
                rider=excluded.rider,generation=excluded.generation""",(oid,rev,state,active,gen))
    snap = dict(id=oid,rev=rev,stage=state,rider=active,generation=gen)
    if strict:
        snap["arrived"]=at_kitchen()
    db.execute("INSERT INTO outbox(request,payload,oid,rev,snapshot) VALUES(?,?,?,?,?)",
               (key,payload,oid,rev,json.dumps(snap)))
    if getattr(db,'postgres',False):
        db.changed.add(oid)
        if action in ('accept','deliver','cancel','release') or (action=='ready' and not active):
            db.match_needed=True
        db.riders.update(r for r in (row['rider'] if row else None,active) if r)
    if before_commit:
        before_commit()
    return snap

def claim(path, now, lease=10):
    with transaction(path) as db:
        row = db.execute("""SELECT * FROM outbox WHERE sent=0 AND lease_until<=?
                            ORDER BY event LIMIT 1""",(now,)).fetchone()
        if row:
            token = row["token"]+1
            db.execute("UPDATE outbox SET token=?,lease_until=? WHERE event=?",
                       (token,now+lease,row["event"]))
            return (row["event"],token,json.loads(row["snapshot"]))

def consume(view, msg):
    snap = msg[2]
    with transaction(view) as db:
        return db.execute("""INSERT INTO display VALUES(?,?,?) ON CONFLICT(oid)
                          DO UPDATE SET rev=excluded.rev,snapshot=excluded.snapshot
                          WHERE excluded.rev>display.rev""",
                          (snap["id"],snap["rev"],json.dumps(snap))).rowcount

def ack(path, msg):
    with transaction(path) as db:
        return db.execute("UPDATE outbox SET sent=1 WHERE event=? AND token=? AND sent=0",
                          msg[:2]).rowcount

def fetch_display(db, oid):
    row = db.execute("SELECT snapshot FROM display WHERE oid=?",(oid,)).fetchone()
    return json.loads(row[0]) if row else None

def read(view, oid):
    with transaction(view, False) as db:
        return fetch_display(db, oid)

@contextmanager
def display_reader(view):
    """Create inside one worker. Release the read transaction after every lookup."""
    db = sqlite3.connect(view, isolation_level=None, timeout=10)
    db.execute("PRAGMA query_only=ON")
    def lookup(oid):
        db.execute("BEGIN")
        try:
            return fetch_display(db, oid)
        finally:
            db.rollback()
    try:
        yield lookup
    finally:
        db.close()

