"""A separate, trusted, local payment simulator with durable lookup and blocking."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase10"))
from shop import transaction, sale, start, confirm, Conflict

def initialize_provider(path):
    with transaction(path) as c:
        c.execute(Path(__file__).with_name("001.sql").read_text())

def find(c,op):
    oid,kind,amount=op
    row=c.execute("SELECT amount,outcome FROM operations WHERE sale=? AND kind=?",(oid,kind)).fetchone()
    if row is not None:
        if row["amount"]!=amount:
            raise Conflict("different amount for existing operation")
        return row["outcome"]

def lookup(path,op):
    with transaction(path,False) as c:
        return find(c,op)

def decide(path,op,block=False):
    """First decision wins, including a block before an in-flight charge arrives."""
    oid,kind,amount=op
    with transaction(path) as c:
        prior=find(c,op)
        if prior:
            return prior
        if kind=="refund" and find(c,(oid,"capture",amount))!="approved":
            raise Conflict("missing capture")
        if block and kind!="capture":
            raise Conflict("only a charge can be blocked")
        outcome="blocked" if block else "approved"
        c.execute("INSERT INTO operations VALUES(?,?,?,?)",(*op,outcome))
        return outcome

def reconcile(db,path,oid,kind,hook=lambda phase:None):
    op=start(db,oid,kind)
    if not op:
        return "idle"
    hook("started")
    outcome=lookup(path,op)
    if outcome is None:
        with transaction(db,False) as c:
            block=kind=="capture" and bool(sale(c,oid)["stopped"])
        hook("before_provider")
        outcome=decide(path,op,block)
    hook("provider_saved")
    if outcome=="approved":
        confirm(db,oid,"sim/"+oid+"/"+kind,kind,op[2])
    elif outcome=="blocked":
        with transaction(db) as c:
            if not sale(c,oid)["stopped"] or kind!="capture":
                raise Conflict("unexpected provider block")
            c.execute("UPDATE tasks SET status='void' WHERE sale=? AND kind='capture' AND status='unknown'",(oid,))
    else:
        raise Conflict("unexpected outcome")
    hook("shop_saved")
    return outcome

class BatchFailure(Exception):
    def __init__(self,failures,finished):
        self.failures=failures
        self.finished=finished
        super().__init__(f"{len(failures)} unresolved operation(s)")

def scan(db,path,hook=lambda phase:None):
    with transaction(db,False) as c:
        jobs=c.execute("""SELECT sale,kind FROM tasks WHERE status IN ('waiting','unknown')
                          ORDER BY sale,kind""").fetchall()
    finished=[]
    failures=[]
    for row in jobs:
        try:
            finished.append(reconcile(db,path,*row,hook))
        except (TimeoutError, Conflict) as exc:
            failures.append((*row,str(exc)))
    if failures:
        raise BatchFailure(failures,finished)
    return finished
