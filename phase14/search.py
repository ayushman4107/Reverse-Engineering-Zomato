"""Fictional flat city. Coordinates in metres. All outlets use the same local time."""
from pathlib import Path
from random import Random
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase13"))
from customer import setup,migrate,transaction,Conflict
from shop import offer,place,line

CANDIDATES="""SELECT o.* FROM bounds b CROSS JOIN outlets o ON o.id=b.id
       WHERE b.x0<=? AND b.x1>=? AND b.y0<=? AND b.y1>=?"""

def city(root,count=5000):
    db,provider=setup(root)
    migrate(db)
    with transaction(db) as c:
        v=c.execute("PRAGMA user_version").fetchone()[0]
        if v in (5,6):return db,provider
        if v!=4:raise RuntimeError("Expected customer version")
        pending=""
        for row in Path(__file__).with_name("005.sql").read_text().splitlines(True):
            pending+=row
            if sqlite3.complete_statement(pending):
                c.execute(pending)
                pending=""
        if pending.strip():raise RuntimeError("Incomplete migration")
        stock=c.execute("SELECT stock FROM menu WHERE id='bowl'").fetchone()[0]
        rows=[(1,"Bowl House",0,0,500,600,840,1,stock),
              (2,"Moon Kitchen",300,400,500,1320,120,1,2),
              (3,"Paused",0,0,500,600,840,0,3),
              (4,"Sold out",0,0,500,600,840,1,0)]
        rng=Random(1405)
        for i in range(5,count+5):
            rows.append((i,"Kitchen "+str(i),rng.randint(-20000,20000),rng.randint(-20000,20000),
                         rng.randint(300,3500),rng.randrange(1440),rng.randrange(1440),
                         rng.randrange(5)!=0,rng.randrange(10)))
        c.executemany("INSERT INTO outlets VALUES(?,?,?,?,?,?,?,?,?)",rows)
    return db,provider

def eligible(row,x,y,second):
    minute=second//60%1440
    first,last=row["opens"],row["closes"]
    hours=first<=minute<last if first<=last else minute>=first or minute<last
    return bool(hours and row["enabled"] and row["available"] and
                (row["x"]-x)**2+(row["y"]-y)**2<=row["radius"]**2)

def search(c,x,y,t):
    candidates=c.execute(CANDIDATES,(x,x,y,y)).fetchall()
    if getattr(c,'postgres',False):c.versions={r['id']:r['menu_version'] for r in candidates}
    ranked=sorted(((r["x"]-x)**2+(r["y"]-y)**2,r["id"]) for r in candidates if eligible(r,x,y,t))
    return len(candidates),[oid for distance,oid in ranked]

def check(c,outlet,x,y,t):
    row=c.execute("SELECT * FROM outlets WHERE id=?",(outlet,)).fetchone()
    if row is None or not eligible(row,x,y,t):
        raise Conflict("outside service conditions")

def quote_for(db,customer,outlet,x,y,t,basket):
    if outlet!=1:
        raise Conflict("only Bowl House has a checkout menu")
    def record(c,key):
        check(c,outlet,x,y,t)
        c.execute("INSERT INTO destinations VALUES(?,?,?,?,?)",(key,outlet,x,y,t))
    return offer(db,customer,basket,t,record_destination=record)

def validate(c,oid,t):
    row=c.execute("SELECT * FROM destinations WHERE quote=?",(oid,)).fetchone()
    if not row or row["checked"]>t:
        raise Conflict("invalid destination")
    check(c,row["outlet"],row["x"],row["y"],t)

def checkout(db,customer,attempt,oid,t):
    return place(db,customer,attempt,oid,t,check_destination=validate)
