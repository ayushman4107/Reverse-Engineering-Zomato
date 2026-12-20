"""Offline, independent design exercise. SQLite, fictional menu and simulated callbacks.
Run with Python 3. No device, external APIs, payment credentials or real transactions.
"""
import json, sqlite3, tempfile, threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def transaction(path):
    db=sqlite3.connect(path,timeout=10,isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()

def initialize(path):
    with transaction(path) as db:
        db.execute("CREATE TABLE menu(id TEXT PRIMARY KEY, price INTEGER, stock INTEGER CHECK(stock>=0), cap INTEGER, version INTEGER)")
        db.execute("INSERT INTO menu VALUES('bowl',20000,3,3,1)")
        db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, customer TEXT, attempt TEXT, snapshot TEXT, total INTEGER, qty INTEGER, state TEXT, UNIQUE(customer,attempt))")
        db.execute("CREATE TABLE ledger(order_id INTEGER, kind TEXT, amount INTEGER, PRIMARY KEY(order_id,kind))")
        db.execute("CREATE TABLE inbox(event TEXT PRIMARY KEY, order_id INTEGER, kind TEXT)")

def line(size,extras=(),note=''):
    if size not in ('regular','large') or len(extras)>2 or any(x not in ('egg','dip') for x in extras):
        raise ValueError('invalid choices')
    return ('bowl',size,tuple(sorted(extras)),note.strip())

def quote(db,basket):
    price,stock,cap,version=db.execute("SELECT price,stock,cap,version FROM menu WHERE id='bowl'").fetchone()
    count=sum(basket.values())
    if not basket or any(type(q)!=int or q<1 for q in basket.values()): raise ValueError('invalid count')
    if count>cap: raise ValueError('purchase limit')
    if count>stock: raise ValueError('shortage')
    rows=[]
    for key,q in sorted(basket.items()):
        dish,size,extras,note=key
        if key!=line(size,extras,note): raise ValueError('unrecognized selection')
        unit=price+{'regular':0,'large':5000}[size]+sum({'egg':2000,'dip':1000}[e] for e in extras)
        rows.append(dict(key=key,quantity=q,unit=unit,amount=unit*q))
    subtotal=sum(r['amount'] for r in rows)
    discount=5000 if subtotal>=60000 else 0
    delivery=3000
    return dict(version=version,rows=rows,subtotal=subtotal,discount=discount,delivery=delivery,
                total=subtotal-discount+delivery,quantity=count)

def submit(path,user,attempt,basket,approved):
    snapshot=json.dumps(approved,sort_keys=True)
    requested=json.dumps([(k,v) for k,v in sorted(basket.items())])
    if requested!=json.dumps([(r['key'],r['quantity']) for r in approved['rows']]):
        raise ValueError('basket changed')
    with transaction(path) as db:
        old=db.execute("SELECT id,snapshot FROM orders WHERE customer=? AND attempt=?",(user,attempt)).fetchone()
        if old:
            if old[1]!=snapshot: raise ValueError('attempt reused')
            return old[0]
        current=quote(db,basket)
        if json.dumps(current,sort_keys=True)!=snapshot: raise ValueError('review new quote')
        db.execute("UPDATE menu SET stock=stock-? WHERE id='bowl'",(current['quantity'],))
        return db.execute("INSERT INTO orders(customer,attempt,snapshot,total,qty,state) VALUES(?,?,?,?,?,'pending')",
                         (user,attempt,snapshot,current['total'],current['quantity'])).lastrowid

def notify(path,oid,event,kind):
    # Only full captures and refunds are modelled. A pending observation cannot undo a final result.
    with transaction(path) as db:
        state,total,qty=db.execute("SELECT state,total,qty FROM orders WHERE id=?",(oid,)).fetchone()
        old=db.execute("SELECT order_id,kind FROM inbox WHERE event=?",(event,)).fetchone()
        if old:
            if old!=(oid,kind): raise ValueError('event conflict')
            return state
        db.execute("INSERT INTO inbox VALUES(?,?,?)",(event,oid,kind))
        if kind=='pending': return state
        if kind=='capture' and state in ('paid','refund_due','refunded'): return state
        if kind=='reject' and state in ('rejected','refund_due','refunded'): return state
        if kind=='refund' and state=='refunded': return state
        transition={('pending','capture'):'paid',('pending','reject'):'rejected',
                    ('rejected','capture'):'refund_due',('paid','reject'):'refund_due',
                    ('refund_due','refund'):'refunded'}
        new=transition.get((state,kind))
        if not new: raise ValueError('invalid transition')
        if kind=='reject': db.execute("UPDATE menu SET stock=stock+? WHERE id='bowl'",(qty,))
        if kind in ('capture','refund'):
            db.execute('INSERT INTO ledger VALUES(?,?,?)',(oid,kind,total if kind=='capture' else -total))
        db.execute('UPDATE orders SET state=? WHERE id=?',(new,oid))
        return new

def expect(message,fn):
    try: fn()
    except ValueError as err:
        assert str(err)==message,err
        return
    raise AssertionError(message)

def run(path):
    initialize(path)
    assert line('regular',['dip','egg'])==line('regular',['egg','dip'])
    assert line('regular')!=line('regular',note='no onions')
    expect('invalid choices',lambda:line(''))
    expect('invalid choices',lambda:line('large',['egg']*3))
    basket={}
    for key in (line('regular'),line('regular'),line('large',['egg'])):
        basket[key]=basket.get(key,0)+1
    assert len(basket)==2
    with transaction(path) as db:
        first=quote(db,basket)
        assert first['total']==65000 and first['discount']==5000
        smaller=quote(db,{line('regular'):2})
        assert smaller['discount']==0 and smaller['total']==43000
        db.execute('UPDATE menu SET cap=2')
        expect('purchase limit',lambda:quote(db,basket))
        db.execute('UPDATE menu SET cap=3,stock=2')
        expect('shortage',lambda:quote(db,basket))
        db.execute('UPDATE menu SET stock=3,price=21000,version=2')
        revised=quote(db,basket)
        assert revised['total']==68000
    expect('review new quote',lambda:submit(path,'A','a',basket,first))
    gate=threading.Barrier(2)
    def buy(user):
        gate.wait(timeout=8)
        return submit(path,user,'a',basket,revised)
    with ThreadPoolExecutor(max_workers=2) as workers:
        ids=list(workers.map(buy,['A','A']))
    assert ids[0]==ids[1]
    expect('attempt reused',lambda:submit(path,'A','a',basket,first))
    expect('shortage',lambda:submit(path,'B','b',basket,revised))
    sequences=[]
    for user,events in [('A',['capture','capture','reject','refund','pending']),('B',['reject','capture','pending','refund','refund'])]:
        oid=submit(path,user,'a',basket,revised)
        states=[]
        for i,kind in enumerate(events):
            event=user+str(i)
            state=notify(path,oid,event,kind)
            assert notify(path,oid,event,kind)==state
            states.append(state)
        assert states[-1]=='refunded'
        sequences.append(states)
    with transaction(path) as db:
        assert db.execute("SELECT stock FROM menu").fetchone()==(3,)
        assert db.execute("SELECT COUNT(*) FROM orders").fetchone()==(2,)
        assert db.execute("SELECT COUNT(*),SUM(amount) FROM ledger GROUP BY order_id").fetchall()==[(2,0),(2,0)]
    # A second race uses a fresh database. Two distinct shoppers want the same last three portions.
    race=path.with_name('stock.db')
    initialize(race)
    def compete(user):
        gate.wait(timeout=8)
        try:
            submit(race,user,'last-three',basket,first)
            return 'reserved'
        except ValueError as err:
            return str(err)
    with ThreadPoolExecutor(max_workers=2) as workers:
        race_results=sorted(workers.map(compete,['C','D']))
    assert race_results==['reserved','shortage']
    with transaction(race) as db:
        assert db.execute("SELECT stock FROM menu").fetchone()==(0,)
        assert db.execute("SELECT COUNT(*) FROM orders").fetchone()==(1,)
    return dict(scope='Synthetic lab only. Amounts in paise.',initial=first,smaller=smaller,revised=revised,
                last_three_race=race_results,
                concurrent_attempt_order_ids=ids,simulated_states=sequences,stock_restored=3,net_per_order=[0,0])

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        result=run(Path(tmp)/'demo.db')
    Path(__file__).with_name('results.json').write_text(json.dumps(result,indent=2))
    print('All checks passed',result['simulated_states'])

