"""Independent prepaid-order prototype. Only simulated provider calls. Integer paise."""
from pathlib import Path
import json
import sqlite3
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"phase04"))
sys.path.insert(0,str(ROOT/"phase06"))
from checkout_lab import line,quote
from orders import transaction,init,change_in_transaction,Conflict

def initialize(db,view):
    init(db,view)
    with transaction(db) as c:
        version=c.execute("PRAGMA user_version").fetchone()[0]
        if version in (2,3,4,5,6):
            return
        if version!=1:
            raise RuntimeError("Unexpected schema")
        pending=""
        for row in Path(__file__).with_name("002.sql").read_text().splitlines(True):
            pending+=row
            if sqlite3.complete_statement(pending):
                c.execute(pending)
                pending=""
        if pending.strip():
            raise RuntimeError("Incomplete migration")

def price(c,basket):
    x=quote(c,basket)
    x.update(currency="INR",tax=0)
    return json.dumps(x,sort_keys=True)

def offer(db,customer,basket,now,*,record_destination=None):
    with transaction(db) as c:
        snapshot=price(c,basket)
        key=uuid4().hex
        c.execute("INSERT INTO quotes VALUES(?,?,?,?)",(key,customer,snapshot,now+60))
        if record_destination:
            record_destination(c,key)
        return key,json.loads(snapshot)

def place(db,customer,attempt,oid,now,*,check_destination=None):
    with transaction(db) as c:
        existing=c.execute("SELECT id FROM sales WHERE customer=? AND attempt=?",(customer,attempt)).fetchone()
        if existing:
            if existing[0]!=oid:
                raise Conflict("attempt changed")
            return oid
        row=c.execute("SELECT * FROM quotes WHERE id=? AND customer=?",(oid,customer)).fetchone()
        if not row or now>=row["expires"]:
            raise Conflict("unavailable quote")
        if c.execute("SELECT 1 FROM sales WHERE id=?",(oid,)).fetchone():
            raise Conflict("used quote")
        if c.execute("PRAGMA user_version").fetchone()[0]>=5:
            if check_destination is None:
                raise Conflict("destination check required")
            check_destination(c,oid,now)
        x=json.loads(row["snapshot"])
        basket={}
        for item in x["rows"]:
            dish,size,extras,note=item["key"]
            basket[line(size,extras,note)]=item["quantity"]
        if price(c,basket)!=row["snapshot"]:
            raise Conflict("price changed")
        c.execute("UPDATE menu SET stock=stock-? WHERE id='bowl'",(x["quantity"],))
        c.execute("INSERT INTO sales(id,customer,attempt,total,qty) VALUES(?,?,?,?,?)",
                  (oid,customer,attempt,x["total"],x["quantity"]))
        c.execute("INSERT INTO tasks(sale,kind) VALUES(?,'capture')",(oid,))
        return oid

def sale(c,oid):
    row=c.execute("SELECT * FROM sales WHERE id=?",(oid,)).fetchone()
    if row is None:
        raise Conflict("missing order")
    return row

def due(c,oid):
    c.execute("UPDATE sales SET payment='refund_due',stopped=1 WHERE id=?",(oid,))
    c.execute("INSERT INTO tasks(sale,kind) VALUES(?,'refund')",(oid,))

def confirm(db,oid,event,kind,amount,fail=None):
    # Trusted provider simulator. A single provider operation exists per (order, kind).
    with transaction(db) as c:
        row=sale(c,oid)
        if type(amount)!=int or row["total"]!=amount:
            raise Conflict("amount mismatch")
        old=c.execute("SELECT sale,kind,amount FROM receipts WHERE event=?",(event,)).fetchone()
        if old:
            if tuple(old)!=(oid,kind,amount):
                raise Conflict("event reused")
            return
        task=c.execute("SELECT status FROM tasks WHERE sale=? AND kind=?",(oid,kind)).fetchone()
        if not task or task[0] not in ("unknown","done"):
            raise Conflict("unexpected confirmation")
        c.execute("INSERT INTO receipts VALUES(?,?,?,?)",(event,oid,kind,amount))
        if task[0]=="done":
            return
        c.execute("UPDATE tasks SET status='done' WHERE sale=? AND kind=?",(oid,kind))
        c.execute("INSERT INTO ledger VALUES(?,?,?)",(oid,kind,amount if kind=="capture" else -amount))
        if fail:
            fail()
        if kind=="refund":
            c.execute("UPDATE sales SET payment='refunded' WHERE id=?",(oid,))
            if getattr(c,'postgres',False):c.changed.add(oid)
        elif row["stopped"]:
            due(c,oid)
        else:
            c.execute("UPDATE sales SET payment='paid' WHERE id=?",(oid,))
            change_in_transaction(c,"paid/"+oid,oid,0,"place")

def release_stock(c,oid,qty):
    if c.execute("PRAGMA user_version").fetchone()[0] in (7,8):
        rows=c.execute("SELECT outlet,sku,qty FROM sale_lines WHERE sale=? ORDER BY outlet,sku",(oid,)).fetchall()
        if sum(r["qty"] for r in rows)!=qty:
            raise Conflict("item counts do not match")
        for r in rows:
            c.execute("UPDATE dishes SET stock=stock+? WHERE outlet=? AND sku=?",
                      (r["qty"],r["outlet"],r["sku"]))
    else:
        c.execute("UPDATE menu SET stock=stock+? WHERE id='bowl'",(qty,))

def act(db,oid,request,rev,action,rider=None,*,minutes=None):
    if action not in ("cancel","refuse","accept","ready","assign","arrive","pickup","deliver") and not (action=="release" and getattr(db,"postgres",False)):
        raise Conflict("unknown action")
    with transaction(db) as c:
        row=sale(c,oid)
        key="actor/"+json.dumps([oid,request])
        if rev==0:
            if action!="cancel" or rider is not None or c.execute("SELECT 1 FROM orders WHERE id=?",(oid,)).fetchone():
                raise Conflict("not awaiting payment")
            if not row["stopped"]:
                c.execute("UPDATE sales SET stopped=1 WHERE id=?",(oid,))
                release_stock(c,oid,row["qty"])
                c.execute("UPDATE tasks SET status='void' WHERE sale=? AND kind='capture' AND status='waiting'",(oid,))
            return None
        if row["payment"]!="paid" and not c.execute("SELECT 1 FROM outbox WHERE request=?",(key,)).fetchone():
            raise Conflict("payment unavailable")
        snapshot=change_in_transaction(c,key,oid,rev,action,rider)
        if minutes is not None:
            if action!='accept' or not getattr(c,'postgres',False) or type(minutes)!=int or minutes not in (10,15,20,30,45):
                raise Conflict('Invalid kitchen estimate')
            c.execute('UPDATE prep_times SET minutes=?,manual=true WHERE oid=? AND NOT manual',(minutes,oid))
        if action in ("cancel","refuse") and not row["stopped"]:
            started=c.execute("PRAGMA user_version").fetchone()[0]>=6 and c.execute(
                "SELECT 1 FROM preparation WHERE sale=?",(oid,)).fetchone()
            if not started:
                release_stock(c,oid,row["qty"])
            due(c,oid)
        return snapshot

def start(db,oid,kind):
    """Commit uncertainty before calling the external simulator."""
    with transaction(db) as c:
        task=c.execute("SELECT status FROM tasks WHERE sale=? AND kind=?",(oid,kind)).fetchone()
        if not task or task[0] in ("done","void"):
            return None
        c.execute("UPDATE tasks SET status='unknown' WHERE sale=? AND kind=?",(oid,kind))
        return (oid,kind,sale(c,oid)["total"])

def status(db,oid):
    with transaction(db,False) as c:
        row=sale(c,oid)
        order=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        net=c.execute("SELECT coalesce(sum(amount),0) FROM ledger WHERE sale=?",(oid,)).fetchone()[0]
        task=c.execute("SELECT status FROM tasks WHERE sale=? AND kind='capture'",(oid,)).fetchone()[0]
        if c.execute("PRAGMA user_version").fetchone()[0] in (7,8):
            available=c.execute("""SELECT o.available FROM outlets o JOIN destinations d ON d.outlet=o.id
                                  WHERE d.quote=?""",(oid,)).fetchone()[0]
        else:
            available=c.execute("SELECT stock FROM menu WHERE id='bowl'").fetchone()[0]
        return dict(stage=order["stage"] if order else ("cancelled" if row["stopped"] else "awaiting_payment"),
                    rev=order["rev"] if order else 0, payment="void" if task=="void" else row["payment"],
                    net=net,stock=available)

