"""Optional persistent classroom store. Refuse incomplete or mismatched stores."""
from pathlib import Path
from contextlib import contextmanager
import argparse
import sqlite3
import sys
from threading import Event
from time import time
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase34"))
from app import Market,serve,transaction,scan

class StoreError(RuntimeError):pass

def metadata(path):
    # Read-only access on reopening. Missing files must not be recreated.
    try:
        c=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
        try:
            rows=c.execute("SELECT marker,created FROM lab_identity").fetchall()
            if len(rows)!=1:raise StoreError("Invalid shop identity")
            if c.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise StoreError("Shop integrity check failed")
            return rows[0]
        finally:c.close()
    except sqlite3.Error as e:raise StoreError("Cannot identify the saved shop") from e

def compare(db,bank):
    # The owner lock is required so another local room cannot change either side here.
    with transaction(db,False) as c:
        tasks={(r[0],r[1]):(r[2],r[3],r[4]) for r in c.execute(
            """SELECT t.sale,t.kind,t.status,s.total,s.stopped FROM tasks t JOIN sales s ON s.id=t.sale""")}
        for oid,payment,stopped in c.execute("SELECT id,payment,stopped FROM sales"):
            capture=tasks.get((oid,"capture"))
            refund=tasks.get((oid,"refund"))
            if not capture:raise StoreError("Missing charge task")
            state=capture[0]
            if state=="void" and not stopped or state=="waiting" and stopped:
                raise StoreError("Charge state disagrees with cancellation")
            expected="pending"
            if state=="done":
                expected="paid" if not stopped else "refund_due"
            if bool(refund)!=(expected=="refund_due") or refund and refund[0]=="void":
                raise StoreError("Refund task disagrees with cancellation")
            if refund and refund[0]=="done":expected="refunded"
            if payment!=expected:raise StoreError("Payment label disagrees with tasks")
        ledger={(r[0],r[1]):r[2] for r in c.execute("SELECT sale,kind,amount FROM ledger")}
    with transaction(bank,False) as c:
        decisions={(r[0],r[1]):(r[2],r[3]) for r in c.execute(
            "SELECT sale,kind,amount,outcome FROM operations")}
    for key,(amount,outcome) in decisions.items():
        if key not in tasks or tasks[key][1]!=amount:
            raise StoreError("Unexpected provider record")
        state,_,stopped=tasks[key]
        if outcome=="approved" and state not in ("unknown","done"):
            raise StoreError("Approval cannot be reconciled automatically")
        if outcome=="blocked" and (not stopped or state not in ("unknown","void")):
            raise StoreError("Invalid provider block")
    expected={}
    for key,(state,amount,_) in tasks.items():
        if state=="done":
            if decisions.get(key)!=(amount,"approved"):
                raise StoreError("Confirmed payment is missing at the provider")
            expected[key]=amount if key[1]=="capture" else -amount
    if expected!=ledger:raise StoreError("Local balance entries disagree with the tasks")

def guard_clock(room,clock):
    # Store the last observed shop second, independently of checkout rollback.
    with transaction(room.db) as c:
        c.execute("CREATE TABLE IF NOT EXISTS shop_time(id INTEGER PRIMARY KEY CHECK(id=1), tick INTEGER NOT NULL)")
        tick=int(clock()-room.epoch)
        c.execute("INSERT OR IGNORE INTO shop_time VALUES(1,?)",(tick,))
        last=c.execute("SELECT tick FROM shop_time WHERE id=1").fetchone()[0]
        if tick<last:raise StoreError("Clock earlier than last shop activity")
    def observed():
        nonlocal last
        current=int(clock()-room.epoch)
        if current>last:
            with transaction(room.db) as c:
                c.execute("UPDATE shop_time SET tick=? WHERE id=1",(current,))
            last=current
        return last
    room.elapsed=observed
    observed()

@contextmanager
def saved(root,clock=time,*,customers=4,accounts=False):
    if type(customers)!=int or not 4<=customers<=64:raise ValueError('Choose 4 to 64 profiles')
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    files=("shop","provider","display")
    initialized=any(root.iterdir())
    if initialized and not all((root/n).is_file() for n in (*files,"owner.sqlite")):
        raise StoreError("Use an empty directory or a complete saved shop")
    guard=sqlite3.connect(root/"owner.sqlite",timeout=0,isolation_level=None)
    try:
        try:guard.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as e:raise StoreError("Shop already open") from e
        initialized=initialized or any((root/f).exists() for f in files)
        if initialized:
            identities=[metadata(root/f) for f in files]
            if len(set(identities))!=1:raise StoreError("Files belong to different exercises")
            marker,epoch=identities[0]
            with transaction(root/'shop',False) as c:
                protected=bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='members' AND type='table'").fetchone())
            if protected and not accounts:raise StoreError("Use the account launcher for this shop")
            if clock()<epoch:raise StoreError("Clock predates this shop")
        room=Market(root,clock,customers=customers)
        if initialized:
            room.epoch=epoch
        else:
            marker=uuid4().hex
            for f in files:
                with transaction(root/f) as c:
                    c.execute("CREATE TABLE lab_identity(marker TEXT NOT NULL,created REAL NOT NULL)")
                    c.execute("INSERT INTO lab_identity VALUES(?,?)",(marker,room.epoch))
        compare(room.db,room.bank)
        guard_clock(room,clock)
        # One pass may discover a late payment and create a refund for the next pass.
        for _ in range(2):
            if not scan(room.db,room.bank):break
        compare(room.db,room.bank)
        yield room
    finally:guard.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--store",required=True,type=Path)
    parser.add_argument("--port",type=int,default=0)
    parser.add_argument('--customers',type=int,default=4,metavar='4..64')
    args=parser.parse_args()
    with saved(args.store,customers=args.customers) as room,serve(args.port,room) as url:
        print("Saved market",url,flush=True)
        print("Ctrl+C closes the service. Use the same store folder to reopen.")
        try:Event().wait()
        except KeyboardInterrupt:pass
