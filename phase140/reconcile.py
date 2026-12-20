"""Exercise two concurrent retries, refusal, cancellation and role isolation."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, secrets, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase94'))
from recovery import isolated,ok
from burst import ask

def exercise(control):
    invites=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    def register(staff=False):
        data=dict(username='lab'+secrets.token_hex(6),name='Tester',password=secrets.token_hex(16))
        if staff:data['invite']=invites['Bowl House']
        return ok('','register',data,28712 if staff else 28711)['token']
    a,b,k=register(),register(),register(True)
    kitchen=lambda:ok(k,'state',None,28712)
    stock=lambda:next(d['stock'] for d in kitchen()['menu'] if d['sku']=='main')
    before=stock()
    for action in ('before','refuse','cooking'):
        rev=ok(a)['cart']['revision']
        change=dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False)
        rev=ok(a,'decision',change)['current']['cart']['revision']
        oid=ok(a,'decision',dict(kind='review',revision=rev))['offer']['key']
        purchase=dict(kind='buy',revision=rev,quote=oid)
        assert ask(b,'decision',purchase)[0] in (403,409)
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda _:ask(a,'decision',purchase)[0],range(2)))
        assert 200 in results and set(results)<={200,409},results
        job,=kitchen()['jobs']
        assert job['id']==oid and stock()==before-1
        assert ok(b)['order'] is None
        if action!='refuse':
            if action=='cooking':ok(k,'decision',dict(kind='accept',revision=job['revision'],order=oid),28712)
            order=ok(a)['order']
            assert order['stage']==('cooking' if action=='cooking' else 'placed') and not order['assigned']
            cancel=dict(kind='cancel',order=oid,revision=order['rev'])
            ok(a,'decision',cancel)
            assert ask(a,'decision',cancel)[0]==409
        else:
            ok(k,'decision',dict(kind='refuse',revision=job['revision'],order=oid),28712)
        order=ok(a)['order']
        if order['payment']=='refund_due':
            ok(a,'decision',dict(kind='check',revision=order['rev'],order=oid))
        final=ok(a)['order']
        assert not kitchen()['jobs'] and stock()==before-int(action=='cooking') and final['net']==0,(action,stock(),before,final)
    count=control('exec','-T','db','psql','-XAt','-U','postgres','-d','tiffin','-c',
        'SELECT count(*),sum(amount),count(distinct sale) FROM ledger').strip()
    assert count=='6|0|3',count
    print('Three orders refunded. Only unprepared portions restored. Cross-account replay rejected.')
if __name__=='__main__':isolated(exercise)
