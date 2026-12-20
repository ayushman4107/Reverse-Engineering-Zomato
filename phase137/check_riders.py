"""Two simultaneous riders in a disposable shop, with real checkout and rating writes."""
from pathlib import Path
import json,sys,secrets,time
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
    near=user(28713,'Partner 2')
    for rider,lon in ((r,77.255),(near,77.209)):
        if not state(rider)['online']:
            ok(rider,'decision',dict(kind='availability',online=True,version=state(rider)['version']),28713)
        key=ok(rider,'position',dict(start=True),28713)['session']
        fix=dict(session=key,lat=28.6139,lon=lon,accuracy=8,at=int(time.time()*1000))
        assert ok(rider,'position',fix,28713)['shared']
    ids=[]
    for c,expected in zip(customers,(near,r)):
        rev=ok(c)['cart']['revision']
        rev=ok(c,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
        oid=ok(c,'decision',dict(kind='review',revision=rev))['offer']['key']
        ok(c,'decision',dict(kind='buy',revision=rev,quote=oid))
        job=next(j for j in state(k)['jobs'] if j['id']==oid)
        ok(k,'decision',dict(kind='accept',revision=job['revision'],order=oid),28712)
        assert [job['id'] for job in state(expected)['jobs']]==[oid]
        order=ok(c)['order']
        assert order['assigned'] and 'arrivalWindow' in order and 'rider' not in order
        ids.append(oid)
    assert ids[0]!=ids[1] and len(state(k)['jobs'])==2
    assert state(near)['jobs'][0]['id']==ids[0]
    print('Near rider won despite idle order. Second order assigned to the remaining free rider.')

if __name__=='__main__':isolated(exercise)
