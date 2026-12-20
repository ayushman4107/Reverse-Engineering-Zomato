"""Multi-outlet prototype with one kitchen per sale. Fresh teaching database only."""
from pathlib import Path
import sys
import sqlite3
import json
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"phase26"))
sys.path.insert(0,str(ROOT/"phase14"))
from search import transaction,city,search,check,validate,Conflict
import stock

def setup_market(root):
    db=root/"shop"
    if db.exists():
        with transaction(db,False) as c:
            if c.execute("PRAGMA user_version").fetchone()[0] in (7,8):
                return db,root/"provider"
        raise Conflict("Use a fresh shop directory")
    db,bank=city(root,0)
    stock.install(db)
    with transaction(db) as c:
        sql=""
        for row in Path(__file__).with_name("007.sql").read_text().splitlines(True):
            sql+=row
            if sqlite3.complete_statement(sql):
                c.execute(sql)
                sql=""
        if sql.strip():raise RuntimeError("Incomplete migration")
        c.execute("UPDATE outlets SET available=0")
        c.execute("UPDATE outlets SET opens=660,closes=1320 WHERE id=2")
        c.execute("INSERT INTO outlets VALUES(5,'Garden Table',-250,75,750,480,1140,1,0)")
        c.executemany("INSERT INTO dishes(outlet,sku,label,price,stock) VALUES(?,?,?,?,?)",[
            (1,"main","Regular bowl",20000,3),(1,"side","Cucumber salad",6500,2),
            (2,"main","Pepper noodles",23500,2),(2,"side","Corn dumplings",12000,1),
            (5,"main","Lentil lunch",18000,2),(5,"side","Lemon rice",9500,2)])
    return db,bank

def browse(db,x,y,t,*,trace=None):
    with transaction(db,False) as c:
        if trace:c.set_trace_callback(trace)
        _,ids=search(c,x,y,t)
        return [dict(id=i,name=c.execute("SELECT name FROM outlets WHERE id=?",(i,)).fetchone()[0],
            menu=[dict(r) for r in c.execute("""SELECT outlet,sku,label,price,stock FROM dishes
                WHERE outlet=? AND active=1 AND stock>0 ORDER BY sku""",(i,))]) for i in ids]

def price(c,outlet,items):
    if type(outlet)!=int or not items:raise Conflict("empty basket")
    rows=[]
    seen=set()
    for vendor,sku,qty in items:
        if type(vendor)!=int or vendor!=outlet:raise Conflict("one kitchen per order")
        if type(sku)!=str or sku in seen or type(qty)!=int or not 1<=qty<=3:
            raise Conflict("invalid line")
        seen.add(sku)
        row=c.execute("SELECT * FROM dishes WHERE outlet=? AND sku=? AND active=1",(outlet,sku)).fetchone()
        if not row or qty>row["stock"]:raise Conflict("item unavailable")
        rows.append(dict(sku=sku,qty=qty,label=row["label"],unit=row["price"],version=row["version"]))
    rows.sort(key=lambda r:r["sku"])
    subtotal=sum(r["qty"]*r["unit"] for r in rows)
    discount=5000 if subtotal>=60000 else 0
    return dict(outlet=outlet,rows=rows,currency="INR",subtotal=subtotal,discount=discount,
                delivery=3000,total=subtotal-discount+3000)

def checkout_terms(bill,terms):
    if terms is None:return bill
    if (type(terms)!=dict or set(terms)!={'coupon','method','drop'}
        or terms['method'] not in ('Card','UPI')
        or terms['drop'] not in ('Ring the bell','Leave at the door','Meet outside')
        or terms['coupon'] not in ('','LANE30')):
        raise Conflict('Choose valid checkout options.')
    if terms['coupon']:
        if bill['subtotal']<25000:raise Conflict('LANE30 needs at least 250 rupees of food.')
        bill['total']-=bill['delivery']
        bill['delivery']=0
    bill['checkout']=terms
    return bill

def quote_for(db,user,outlet,items,x,y,t):
    with transaction(db) as c:
        check(c,outlet,x,y,t)
        price_data=price(c,outlet,items)
        oid=uuid4().hex
        c.execute("INSERT INTO quotes VALUES(?,?,?,?)",(oid,user,json.dumps(price_data),t+60))
        c.execute("INSERT INTO destinations VALUES(?,?,?,?,?)",(oid,outlet,x,y,t))
        return oid,price_data

def purchase(db,user,attempt,oid,t,*,after_line=None):
    with transaction(db) as c:
        old=c.execute("SELECT id FROM sales WHERE customer=? AND attempt=?",(user,attempt)).fetchone()
        if old:
            if old[0]!=oid:raise Conflict("attempt changed")
            return oid
        row=c.execute("""SELECT q.snapshot,d.outlet FROM quotes q JOIN destinations d ON d.quote=q.id
                         WHERE q.id=? AND q.customer=? AND q.expires>?""",(oid,user,t)).fetchone()
        if not row or c.execute("SELECT 1 FROM sales WHERE id=?",(oid,)).fetchone():
            raise Conflict("offer unavailable")
        if getattr(c,"postgres",False):
            c.execute("SELECT sku FROM dishes WHERE outlet=? AND sku=ANY(?) ORDER BY sku FOR UPDATE",
                      (row["outlet"],[line["sku"] for line in json.loads(row["snapshot"])["rows"]]))
        validate(c,oid,t)
        data=json.loads(row["snapshot"])
        outlet=row["outlet"]
        items=[(outlet,r["sku"],r["qty"]) for r in data["rows"]]
        expected=checkout_terms(price(c,outlet,items),data.get('checkout'))
        if 'heat' in data:
            heat=c.execute("SELECT heat FROM seasoning WHERE customer=?",(user,)).fetchone()
            if heat:expected['heat']=heat[0]
        if expected!=data:raise Conflict("review changed menu")
        c.execute("INSERT INTO sales(id,customer,attempt,total,qty) VALUES(?,?,?,?,?)",
                  (oid,user,attempt,data["total"],sum(r["qty"] for r in data["rows"])))
        for r in data["rows"]:
            changed=c.execute("UPDATE dishes SET stock=stock-? WHERE outlet=? AND sku=? AND stock>=?",
                              (r["qty"],outlet,r["sku"],r["qty"]))
            if changed.rowcount!=1:raise Conflict("stock changed")
            c.execute("INSERT INTO sale_lines VALUES(?,?,?,?,?)",(oid,outlet,r["sku"],r["qty"],r["unit"]))
            if after_line:after_line()
        c.execute("INSERT INTO tasks(sale,kind) VALUES(?,'capture')",(oid,))
        return oid
