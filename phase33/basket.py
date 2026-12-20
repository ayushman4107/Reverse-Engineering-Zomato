"""One open basket per synthetic customer. Each edit sets an absolute quantity."""
from pathlib import Path
import json
import sqlite3
import sys
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase30"))
from market import setup_market,transaction,price,purchase,Conflict,check,checkout_terms

def install_options(c):
    c.execute("""CREATE TABLE IF NOT EXISTS meal_reviews(
        oid text PRIMARY KEY REFERENCES orders(id),stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),
        comment text NOT NULL CHECK(length(comment)<=240))""")
    c.execute("""CREATE TABLE IF NOT EXISTS seasoning(
        customer text PRIMARY KEY,sku text NOT NULL CHECK(sku='main'),
        heat text NOT NULL CHECK(heat IN ('Mild','Hot')),
        FOREIGN KEY(customer,sku) REFERENCES cart_items(customer,sku) ON DELETE CASCADE)""")

def setup(root):
    db,bank=base_setup(root)
    with transaction(db) as c:install_options(c)
    return db,bank

def base_setup(root):
    db,bank=setup_market(root)
    with transaction(db) as c:
        version=c.execute("PRAGMA user_version").fetchone()[0]
        if version==8:return db,bank
        if version!=7:raise RuntimeError("Expected catalogue version seven")
        sql=""
        for row in Path(__file__).with_name("008.sql").read_text().splitlines(True):
            sql+=row
            if sqlite3.complete_statement(sql):
                c.execute(sql)
                sql=""
        if sql.strip():raise RuntimeError("Incomplete migration")
    return db,bank

def current(c,user,expected=None):
    cart=c.execute("SELECT * FROM carts WHERE customer=?",(user,)).fetchone()
    if not cart:raise Conflict("missing customer basket")
    if expected is not None and (type(expected)!=int or cart["revision"]!=expected):
        raise Conflict("basket changed")
    items=dict(c.execute("SELECT sku,qty FROM cart_items WHERE customer=? ORDER BY sku",(user,)))
    result=dict(cart,items=items)
    if 'main' in items:
        row=c.execute('SELECT heat FROM seasoning WHERE customer=?',(user,)).fetchone()
        if row:result['heat']=row[0]
    return result

def open_cart(db,user,x=100,y=100):
    with transaction(db) as c:
        c.execute("INSERT OR IGNORE INTO carts(customer,x,y) VALUES(?,?,?)",(user,x,y))
        return current(c,user)

def read(db,user):
    with transaction(db,False) as c:return current(c,user)

def edit(db,user,rev,outlet,sku,qty,t,*,switch=False,options=None):
    if options is not None and (sku!='main' or not qty or type(options)!=dict
            or set(options)!={'heat','side'} or options['heat'] not in ('Mild','Regular','Hot')
            or type(options['side'])!=bool):
        raise Conflict("Invalid dish options")
    if type(rev)!=int or type(outlet)!=int or type(sku)!=str or type(qty)!=int or not 0<=qty<=3 or type(switch)!=bool:
        raise Conflict("invalid change")
    with transaction(db) as c:
        cart=current(c,user,rev)
        foreign=cart["outlet"] not in (None,outlet)
        if foreign and not (switch and qty):
            raise Conflict("confirm kitchen replacement")
        if qty:
            check(c,outlet,cart["x"],cart["y"],t)
            price(c,outlet,[(outlet,sku,qty)])
        if foreign:
            c.execute("DELETE FROM cart_items WHERE customer=?",(user,))
        if options is None and not foreign and cart["items"].get(sku,0)==qty:return cart
        if qty:
            c.execute("""INSERT INTO cart_items VALUES(?,?,?)
                         ON CONFLICT(customer,sku) DO UPDATE SET qty=excluded.qty""",(user,sku,qty))
        else:
            c.execute("DELETE FROM cart_items WHERE customer=? AND sku=?",(user,sku))
        if options:
            c.execute("DELETE FROM seasoning WHERE customer=?",(user,))
            if options['heat']!='Regular':
                c.execute("INSERT INTO seasoning VALUES(?, 'main', ?)",(user,options['heat']))
            if options['side']:
                n=1 if foreign else cart['items'].get('side',0)+1
                price(c,outlet,[(outlet,'side',n)])
                c.execute("""INSERT INTO cart_items VALUES(?,'side',?)
                         ON CONFLICT(customer,sku) DO UPDATE SET qty=excluded.qty""",(user,n))
        has_item=c.execute("SELECT 1 FROM cart_items WHERE customer=?",(user,)).fetchone()
        c.execute("UPDATE carts SET revision=revision+1,outlet=? WHERE customer=?",
                  (outlet if has_item else None,user))
        return current(c,user)

def move(db,user,rev,x,y):
    if any(type(k)!=int for k in (rev,x,y)):raise Conflict("invalid address")
    with transaction(db) as c:
        cart=current(c,user,rev)
        if (cart["x"],cart["y"])!=(x,y):
            c.execute("UPDATE carts SET x=?,y=?,revision=revision+1 WHERE customer=?",(x,y,user))
        return current(c,user)

def review(db,user,rev,t,terms=None):
    if type(rev)!=int:raise Conflict("invalid change")
    with transaction(db) as c:
        cart=current(c,user,rev)
        outlet=cart["outlet"]
        if not cart["items"]:raise Conflict("empty basket")
        check(c,outlet,cart["x"],cart["y"],t)
        data=price(c,outlet,[(outlet,k,v) for k,v in cart["items"].items()])
        checkout_terms(data,terms)
        if 'heat' in cart:data['heat']=cart['heat']
        oid=uuid4().hex
        c.execute("INSERT INTO quotes VALUES(?,?,?,?)",(oid,user,json.dumps(data),t+60))
        c.execute("INSERT INTO destinations VALUES(?,?,?,?,?)",(oid,outlet,cart["x"],cart["y"],t))
        c.execute("INSERT INTO cart_quotes VALUES(?,?,?)",(oid,user,rev))
        return oid,data

def buy(db,user,attempt,oid,t,**hooks):
    try:return purchase(db,user,attempt,oid,t,**hooks)
    except sqlite3.IntegrityError as e:
        if str(e) in ("basket changed","offer withdrawn"):raise Conflict(str(e)) from e
        raise
