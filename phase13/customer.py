"""A customer-only, complete read with a revision independent of delivery commands."""
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase12"))
from handoff import setup,transaction,Conflict

def migrate(db):
    with transaction(db) as c:
        v=c.execute("PRAGMA user_version").fetchone()[0]
        if v in (4,5,6):return
        if v!=3:raise RuntimeError("Expected handoff version")
        pending=""
        for line in Path(__file__).with_name("004.sql").read_text().splitlines(True):
            pending+=line
            if sqlite3.complete_statement(pending):
                c.execute(pending)
                pending=""
        if pending.strip():raise RuntimeError("Incomplete migration")

def fetch(db,customer,oid,known=None):
    # Caller provides an already established local identity.
    with transaction(db,False) as c:
        row=c.execute("""SELECT s.id,s.total,s.stopped,s.payment,t.status,o.stage,o.rev,v.revision
          FROM sales s JOIN customer_versions v ON s.id=v.sale
          JOIN tasks t ON t.sale=s.id AND t.kind='capture'
          LEFT JOIN orders o ON o.id=s.id WHERE s.id=? AND s.customer=?""",(oid,customer)).fetchone()
        if not row:raise Conflict("not found")
        if row["revision"]==known:return None
        return dict(id=oid,version=row["revision"],delivery_version=row["rev"] or 0,
                    order=row["stage"] or ("cancelled" if row["stopped"] else "awaiting_payment"),
                    payment="void" if row["status"]=="void" else row["payment"],
                    total=row["total"],currency="INR")

class Screen:
    def __init__(self,oid):
        self.oid=oid
        self.current=None
    def apply(self,message):
        if not message or message["id"]!=self.oid:return False
        if self.current and message["version"]<=self.current["version"]:return False
        self.current=message.copy()
        return True
