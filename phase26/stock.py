"""Optional version-six inventory rule. Upgrade active unstarted sales only."""
from pathlib import Path
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase06"))
from orders import transaction

def install(db):
    with transaction(db) as c:
        v=c.execute("PRAGMA user_version").fetchone()[0]
        if v==6:return
        if v!=5:raise RuntimeError("Inventory expects schema five")
        if c.execute("SELECT 1 FROM orders WHERE stage!='placed'").fetchone():
            raise RuntimeError("Existing preparation history requires reconciliation")
        sql=""
        for line in Path(__file__).with_name("006.sql").read_text().splitlines(True):
            sql+=line
            if sqlite3.complete_statement(sql):
                c.execute(sql)
                sql=""
        if sql.strip():raise RuntimeError("Incomplete migration")

def totals(db):
    with transaction(db,False) as c:
        remaining=c.execute("SELECT stock FROM menu WHERE id='bowl'").fetchone()[0]
        available=c.execute("SELECT available FROM outlets WHERE id=1").fetchone()[0]
        if remaining!=available:raise RuntimeError("Listing stock is stale")
        prep=c.execute("""SELECT coalesce(sum(p.portions),0),coalesce(sum(p.portions*s.stopped),0)
                           FROM preparation p JOIN sales s ON p.sale=s.id""").fetchone()
        held=c.execute("""SELECT coalesce(sum(qty),0) FROM sales s WHERE stopped=0 AND
                          NOT EXISTS(SELECT 1 FROM preparation p WHERE p.sale=s.id)""").fetchone()[0]
        return dict(available=remaining,held=held,started=prep[0],cancelled_after_start=prep[1])
