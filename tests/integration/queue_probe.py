"""Reproduce candidate exclusion in a disposable shop. Run tests.integration.queue_probe."""
import json,secrets
from tests.integration.recovery import isolated,ok

def exercise(control):
    codes=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    def user(port=28711,staff=None):
        data=dict(username='trial'+secrets.token_hex(4),name='Test',password=secrets.token_hex(12))
        if staff:data['invite']=codes[staff]
        return ok('','register',data,port)['token']
    a,b=user(),user()
    k=user(28712,'Bowl House')
    r=user(28713,'Partner 1')
    def queue():
        return ok(k,'state',None,28712)['jobs']
    def kitchen(oid,kind,**opts):
        job=next(j for j in queue() if j['id']==oid)
        ok(k,'decision',dict(kind=kind,order=oid,revision=job['revision'],**opts),28712)
    def buy(c):
        rev=ok(c)['cart']['revision']
        rev=ok(c,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
        oid=ok(c,'decision',dict(kind='review',revision=rev))['offer']['key']
        ok(c,'decision',dict(kind='buy',revision=rev,quote=oid))
        return oid
    first=buy(a)
    kitchen(first,'accept',minutes=30)
    second=buy(b)
    kitchen(second,'accept',minutes=10)
    kitchen(second,'ready')
    def snapshot():
        return [(o['stage'],o['assigned']) for o in [ok(c)['order'] for c in (a,b)]]
    before=snapshot()
    assert before==[('cooking',False),('ready',False)],before
    def online(token):
        state=ok(token,'state',None,28713)
        ok(token,'decision',dict(kind='availability',online=True,version=state['version']),28713)
        return ok(token,'state',None,28713)['jobs'][0]['id']
    owner=online(r)
    after=snapshot()
    print('Before',before,'one rider',after,flush=True)
    assert owner==first and after==[('cooking',True),('ready',False)]
    assert online(user(28713,'Partner 2'))==second
    print('Second rider control',snapshot(),flush=True)
if __name__=='__main__':isolated(exercise)
