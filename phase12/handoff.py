"""Phase 1.2. Restaurant handoff and role-specific views over one consistent local read."""
import json
from pathlib import Path
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase11"))
from provider import initialize_provider,scan
from shop import initialize,offer,place,line,act,transaction,sale,Conflict

def upgrade(db):
    with transaction(db) as c:
        version=c.execute("PRAGMA user_version").fetchone()[0]
        if version in (3,4,5,6):
            return
        if version!=2:
            raise RuntimeError("Expected sales schema")
        pending=""
        for row in Path(__file__).with_name("003.sql").read_text().splitlines(True):
            pending+=row
            if sqlite3.complete_statement(pending):
                c.execute(pending)
                pending=""
        if pending.strip():
            raise RuntimeError("Incomplete migration")

def setup(root):
    db=root/"shop"
    bank=root/"provider"
    initialize(db,root/"display")
    initialize_provider(bank)
    upgrade(db)
    return db,bank

def views(db,oid):
    # Trusted teaching console. It produces all roles together. No external access.
    with transaction(db,False) as c:
        s=sale(c,oid)
        row=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        history=[json.loads(r[0]) for r in c.execute(
            "SELECT snapshot FROM outbox WHERE oid=? ORDER BY rev",(oid,))]
        stage=row["stage"] if row else "cancelled" if s["stopped"] else "awaiting_payment"
        assigned=row["rider"] if row else None
        arrival=bool(assigned and c.execute("SELECT 1 FROM arrivals WHERE oid=? AND generation=? AND rider=?",
                  (oid,row["generation"],assigned)).fetchone())
        can_pick=arrival and stage=="ready"
        tasks=dict(c.execute("SELECT kind,status FROM tasks WHERE sale=?",(oid,)))
        pay="void" if tasks["capture"]=="void" else s["payment"]
        charge=c.execute("SELECT coalesce(sum(amount),0) FROM ledger WHERE sale=?",(oid,)).fetchone()[0]
        return dict(revision=row["rev"] if row else 0,
            customer=dict(order=stage,payment=pay,total=s["total"]),
            restaurant=dict(order=stage,portions=s["qty"],handoff=can_pick) if row else None,
            courier=dict(rider=assigned,arrival_recorded=arrival,can_collect=can_pick,
                collected=stage=="en_route") if assigned else None,
            support=dict(tasks=tasks,net=charge,versions=[x["rev"] for x in history]))

def paid(db,bank,name):
    oid,_=offer(db,name,{line("regular"):1},0)
    place(db,name,"order",oid,1)
    assert views(db,oid)["restaurant"] is None
    scan(db,bank)
    act(db,oid,"accept",1,"accept")
    return oid
