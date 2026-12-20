"""Menu controls scoped to the signed-in outlet. Amounts are whole paise."""
import secrets
from backend.api.app import transaction,Conflict,Invalid

def migrate(db):
    with transaction(db) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS dish_edits(
            id INTEGER PRIMARY KEY,member INTEGER NOT NULL REFERENCES members(id),
            outlet INTEGER NOT NULL,sku TEXT NOT NULL,price INTEGER NOT NULL,stock INTEGER NOT NULL,
            active INTEGER NOT NULL,edited_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(outlet,sku) REFERENCES dishes(outlet,sku))""")

def menu(market,outlet):
    with transaction(market.db,False) as c:
        return [dict(row) for row in c.execute("""SELECT sku,label,price,stock,active,version FROM dishes
            WHERE outlet=? ORDER BY sku""",(outlet,))]

def change(view,cmd):
    if set(cmd)!={'kind','sku','price','stock','active','version','previousStock'}:
        raise Invalid('Expected one item and its previous version.')
    if (type(cmd['sku'])!=str or type(cmd['active'])!=bool or
        any(type(cmd[k])!=int or not 0<=cmd[k]<2**31 for k in ('price','stock','version','previousStock'))
        or not 100<=cmd['price']<=1000000 or cmd['stock']>999):
        raise Invalid('Use a price from 1 to 10000 rupees and up to 999 portions.')
    with transaction(view.market.db) as c:
        row=c.execute('SELECT * FROM dishes WHERE outlet=? AND sku=?',(view.identity,cmd['sku'])).fetchone()
        if not row or (row['version'],row['stock'])!=(cmd['version'],cmd['previousStock']):
            raise Conflict('The item changed. Check the latest stock and price before saving.')
        values=(cmd['stock'],cmd['price'],int(cmd['active']))
        if values==(row['stock'],row['price'],row['active']):return
        # Stock-only changes should not invalidate quotes for portions still available.
        if values[1:]==(row['price'],row['active']):
            c.execute('UPDATE dishes SET stock=? WHERE outlet=? AND sku=?',(values[0],view.identity,cmd['sku']))
        else:
            c.execute('UPDATE dishes SET stock=?,price=?,active=? WHERE outlet=? AND sku=?',
                      (*values,view.identity,cmd['sku']))
        c.execute('INSERT INTO dish_edits(member,outlet,sku,stock,price,active) VALUES(?,?,?,?,?,?)',
                  (view.uid,view.identity,cmd['sku'],*values))
    view.market.signals['restaurant',view.identity]=secrets.token_hex(8)

