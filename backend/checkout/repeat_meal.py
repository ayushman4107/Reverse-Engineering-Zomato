"""Build a basket from a saved meal. This operation cannot place an order."""
import json
from backend.checkout.basket import current,transaction,price,check,Conflict

def repeat(db,user,revision,order,t,replace=False):
    if type(revision)!=int or type(order)!=str or len(order)!=32 or type(replace)!=bool:
        raise Conflict("Invalid meal selection")
    with transaction(db) as c:
        cart=current(c,user,revision)
        if cart['items'] and not replace:
            raise Conflict("Confirm basket replacement")
        row=c.execute("""SELECT q.snapshot,d.outlet FROM sales s
            JOIN quotes q ON q.id=s.id AND q.customer=s.customer
            JOIN destinations d ON d.quote=s.id
            JOIN orders o ON o.id=s.id
            WHERE s.id=? AND s.customer=? AND o.stage='delivered' AND s.payment='paid'""",
            (order,user)).fetchone()
        if not row:raise Conflict("Choose a delivered meal")
        outlet=row['outlet']
        check(c,outlet,cart['x'],cart['y'],t)
        prior=json.loads(row['snapshot'])
        items=[(outlet,r['sku'],r['qty']) for r in prior['rows']]
        try:bill=price(c,outlet,items)
        except Conflict as e:raise Conflict("Some portions are unavailable. Your basket is unchanged.") from e
        if [(r['sku'],r['label']) for r in bill['rows']]!=[(r['sku'],r['label']) for r in prior['rows']]:
            raise Conflict("A dish has changed. Choose it from the menu.")
        c.execute("DELETE FROM cart_items WHERE customer=?",(user,))
        c.executemany("INSERT INTO cart_items(customer,sku,qty) VALUES(?,?,?)",
                      [(user,sku,qty) for _,sku,qty in items])
        if 'heat' in prior:
            c.execute("INSERT INTO seasoning VALUES(?,'main',?)",(user,prior['heat']))
        c.execute("UPDATE carts SET outlet=?,revision=revision+1 WHERE customer=?",(outlet,user))
        return dict(previous=prior['total'],estimate=bill['total'])

