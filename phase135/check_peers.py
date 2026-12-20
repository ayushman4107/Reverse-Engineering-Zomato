"""Four independent accounts in a disposable shop, with real checkout and rating writes."""
from pathlib import Path
import json,sys,secrets
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase94'))
from recovery import isolated,ok

def exercise(control):
    invites=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    def user(port=28711,staff=None):
        data=dict(username='demo'+secrets.token_hex(5),name='Tester',password=secrets.token_hex(16))
        if staff:data['invite']=invites[staff]
        return ok('','register',data,port)['token']
    customers=[user() for _ in range(4)]
    k,r=user(28712,'Bowl House'),user(28713,'Partner 1')
    def state(token):return ok(token,'state',None,28712 if token==k else 28713)
    def action(token,kind):
        job=state(token)['jobs'][0]
        ok(token,'decision',dict(kind=kind,revision=job['revision'],order=job['id']),28712 if token==k else 28713)
    d=state(k)['menu'][0]
    ok(k,'decision',dict(kind='menu',sku='main',stock=10,previousStock=d['stock'],
        price=d['price'],version=d['version'],active=True),28712)
    if not state(r)['online']:
        ok(r,'decision',dict(kind='availability',online=True,version=state(r)['version']),28713)
    def band(token):
        return next(v['weight'] for v in ok(token)['suggestions']['popular'] if v['id']==1)
    for i,c in enumerate(customers[:3]):
        rev=ok(c)['cart']['revision']
        rev=ok(c,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
        oid=ok(c,'decision',dict(kind='review',revision=rev))['offer']['key']
        ok(c,'decision',dict(kind='buy',revision=rev,quote=oid))
        assert not band(customers[-1])
        action(k,'accept')
        action(r,'arrive')
        window=ok(c)['order']['arrivalWindow']
        assert 1<=window['low']<window['high']
        action(k,'ready')
        action(r,'pickup')
        assert 'arrivalWindow' not in ok(c)['order']
        action(r,'deliver')
        assert band(customers[-1])==int(i==2) and not band(c)
        assert ok(c)['suggestions']['personal'][0]['id']==1
    ok(c,'decision',dict(kind='rate',order=oid,stars=1,comment='Private demo comment'))
    assert not band(customers[-1])
    assert next(v for v in ok(c)['suggestions']['personal'] if v['id']==1)['weight']<0
    assert 'Private demo comment' not in json.dumps(ok(customers[-1]))
    print('Four accounts: popularity threshold, own exclusion, ETA transition, private rating and demotion passed')

if __name__=='__main__':isolated(exercise)
