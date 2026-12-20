"""Isolated test-only clients. No mounted files, no shared cookies, one client process per role."""
from pathlib import Path
import json,os,subprocess,secrets,time
from contextlib import ExitStack

CLIENT="""import sys,ssl,json,urllib.request,urllib.error,socket
ca=json.loads(input())
ctx=ssl.create_default_context(cadata=ca)
print(json.dumps(socket.gethostname()))
for line in sys.stdin:
    origin,path,body,token=json.loads(line)
    req=urllib.request.Request(origin+'/'+path,None if body is None else json.dumps(body).encode(),
        headers={'Origin':origin,'Content-Type':'application/json','Authorization':'Bearer '+token})
    try:r=urllib.request.urlopen(req,context=ctx,timeout=10)
    except urllib.error.HTTPError as e:r=e
    with r:print(json.dumps([r.status,json.load(r)]))
"""

class Client:
    def __init__(self,stack,cert,index):
        self.base='https://api:'+str(8711+index)
        self.process=subprocess.Popen(['docker','run','--rm','-i','--network','tiffin-test75_edge',
            '--read-only','--cap-drop=ALL','python:3.12-slim','python','-Bu','-c',CLIENT],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        stack.callback(self.close)
        self.token=''
        self.host=self.exchange(cert)
    def exchange(self,obj):
        print(json.dumps(obj),file=self.process.stdin,flush=True)
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Client disconnected')
        return json.loads(line)
    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=30)
    def ask(self,path='state',body=None,status=200,auth=None):
        code,result=self.exchange([self.base,path,body,self.token if auth is None else auth])
        if code!=status:raise RuntimeError((path,code,result.get('error','request failed')))
        return result
    def act(self,kind,**kw):return self.ask('decision',dict(kind=kind,**kw))

def check(compose):
    def control(*args):
        return subprocess.run(compose+list(args),text=True,capture_output=True,check=True).stdout
    def file(path):return control('exec','-T','api','cat',path)
    cert=file('/store/ca.crt')
    codes=json.loads(file('/operator/invitations'))
    private=Path(os.environ['SHOP_SECRET']).with_name('test-credentials.json')
    if not private.exists():
        private.write_text(json.dumps([secrets.token_hex(18) for _ in range(3)]))
    passwords=json.loads(private.read_text())
    with ExitStack() as stack:
        clients=[Client(stack,cert,i) for i in range(3)]
        assert len({c.host for c in clients})==3
        for i,c in enumerate(clients):
            role=['customer','restaurant','rider'][i]
            assert c.ask('health')['role']==role
            c.ask(status=401)
            c.login=dict(username='probe-'+role,password=passwords[i])
            staff=['','Bowl House','Partner 1'][i]
            if staff in codes or (not i and 'Bowl House' in codes):
                body=dict(c.login,name='Tester')
                if staff:body['invite']=codes[staff]
                try:grant=c.ask('register',body)
                except RuntimeError as err:
                    if err.args[0][1]!=409:raise
                    grant=c.ask('login',c.login)
            else:grant=c.ask('login',c.login)
            c.token=grant['token']
        a,k,r=clients
        k.ask(auth=a.token,status=401)
        if not r.ask()['online']:r.act('availability',online=True,version=r.ask()['version'])
        dish=k.ask()['menu'][0]
        if dish['stock']<2:k.act('menu',sku='main',stock=8,previousStock=dish['stock'],price=dish['price'],active=True,version=dish['version'])
        rev=a.ask()['cart']['revision']
        rev=a.act('edit',revision=rev,outlet=1,sku='main',qty=1,switch=False)['current']['cart']['revision']
        key=a.act('review',revision=rev)['offer']['key']
        a.act('buy',revision=rev,quote=key)
        a.ask('decision',dict(kind='accept',revision=1,order=key),403)
        print('Three isolated HTTPS clients signed in. Role checks passed.')
        for client,kind in [(k,'accept'),(r,'arrive'),(k,'ready'),(r,'pickup'),(r,'deliver')]:
            ticket=next(j for j in client.ask()['jobs'] if j['id']==key)
            if kind=='arrive':
                assert ticket['assigned'] and ticket['items'] and ticket['destination']
                assert a.ask()['order']['assigned']
                r.ask('decision',dict(kind='assign',revision=ticket['revision'],order=key),403)
            assert kind in ticket['actions']
            client.act(kind,order=key,revision=ticket['revision'])
        assert a.ask()['order']['stage']=='delivered'
        print('Shared order delivered. Restarting only the test backend.')
        control('restart','api')
        for _ in range(50):
            time.sleep(.5)
            if 'healthy' in control('ps','--format','{{.Health}}','api'):break
        for c in clients:
            c.ask('me',status=401)
            c.token=c.ask('login',c.login)['token']
        order=a.ask()['order']
        assert order['id']==key and order['stage']=='delivered'
        assert not r.ask()['online']
        print('Tokens revoked, all three sign-ins restored, receipt preserved, rider offline.')


        # One available partner and two customers on different connections.
        from concurrent.futures import ThreadPoolExecutor
        b=Client(stack,cert,0)
        b.login=dict(username='buyer-'+secrets.token_hex(5),password=secrets.token_hex(14))
        b.token=b.ask('register',dict(b.login,name='Buyer'))['token']
        def stock(n):
            dish=k.ask()['menu'][0]
            k.act('menu',sku=dish['sku'],stock=n,previousStock=dish['stock'],price=dish['price'],active=True,version=dish['version'])
        def offer(client):
            rev=client.ask()['cart']['revision']
            rev=client.act('edit',revision=rev,outlet=1,sku='main',qty=1,switch=False)['current']['cart']['revision']
            return dict(kind='buy',revision=rev,quote=client.act('review',revision=rev)['offer']['key'])
        def step(client,kind,key):
            job=next(j for j in client.ask()['jobs'] if j['id']==key)
            client.act(kind,order=key,revision=job['revision'])
        stock(2)
        keys=[]
        for buyer in (a,b):
            cmd=offer(buyer)
            buyer.ask('decision',cmd)
            keys.append(cmd['quote'])
            step(k,'accept',keys[-1])
            assert not buyer.ask()['order']['assigned']
        assert not r.ask()['jobs']
        r.act('availability',online=True,version=r.ask()['version'])
        assert [j['id'] for j in r.ask()['jobs']]==keys[:1]
        r.ask('decision',dict(kind='arrive',order=keys[1],revision=2),403)
        for key in keys:
            assert [j['id'] for j in r.ask()['jobs']]==[key]
            for client,kind in [(r,'arrive'),(k,'ready'),(r,'pickup'),(r,'deliver')]:step(client,kind,key)
        print('Two waiting tickets dispatched in order. Hidden ticket access denied.')
        stock(1)
        requests=[(client,offer(client)) for client in (a,b)]
        def race(pair):
            client,cmd=pair
            return client.exchange([client.base,'decision',cmd,client.token])[0]
        with ThreadPoolExecutor(2) as pool:results=list(pool.map(race,requests))
        assert sorted(results)==[200,409],results
        winner,cmd=requests[results.index(200)]
        assert k.ask()['menu'][0]['stock']==0 and len(k.ask()['jobs'])==1
        step(k,'refuse',cmd['quote'])
        assert k.ask()['menu'][0]['stock']==1 and winner.ask()['order']['payment']=='refunded'
        stock(8)
        print('Concurrent last portion sold once. Refusal restored stock and refunded.')

        # Concurrent sessions for one kitchen, plus a different kitchen with no access.
        extra=private.with_name('extra-test-credentials.json')
        if not extra.exists():extra.write_text(json.dumps([secrets.token_hex(18) for _ in range(2)]))
        other_passwords=json.loads(extra.read_text())
        invitations=json.loads(file('/operator/invitations'))
        def staff(port,staff_name,index):
            client=Client(stack,cert,port)
            client.login=dict(username='additional-'+str(index),password=other_passwords[index])
            if staff_name in invitations:
                grant=client.ask('register',dict(client.login,name='Tester',invite=invitations[staff_name]))
            else:grant=client.ask('login',client.login)
            client.token=grant['token']
            return client
        other=staff(1,'Moon Kitchen',0)
        partner=staff(2,'Partner 2',1)
        partner.act('availability',online=True,version=partner.ask()['version'])
        second=Client(stack,cert,1)
        second.token=second.ask('login',k.login)['token']
        keys=[]
        for buyer in (a,b):
            cmd=offer(buyer)
            buyer.ask('decision',cmd)
            buyer.ask('decision',cmd)
            keys.append(cmd['quote'])
        assert len(k.ask()['jobs'])==2 and k.ask()['menu'][0]['stock']==6
        assert not other.ask()['jobs']
        other.ask('decision',dict(kind='accept',order=keys[0],revision=1),403)
        with ThreadPoolExecutor(2) as pool:
            futures=[pool.submit(step,client,'accept',key) for client,key in zip((k,second),keys)]
            for future in futures:future.result()
        trips=[client.ask()['jobs'] for client in (r,partner)]
        assert all(len(jobs)==1 for jobs in trips)
        assert {jobs[0]['id'] for jobs in trips}==set(keys)
        for client,jobs in zip((r,partner),trips):
            step(client,'arrive',jobs[0]['id'])
            step(k,'ready',jobs[0]['id'])
        control('restart','api')
        for _ in range(60):
            time.sleep(.5)
            if 'healthy' in control('ps','--format','{{.Health}}','api'):break
        for client in (a,b,k,r,partner):
            client.token=client.ask('login',client.login)['token']
        for client,jobs in zip((r,partner),trips):
            ticket=client.ask()['jobs'][0]
            assert ticket['id']==jobs[0]['id'] and ticket['actions']==['pickup','release']
            step(client,'pickup',ticket['id'])
            step(client,'deliver',ticket['id'])
        assert all(client.ask()['order']['stage']=='delivered' for client in (a,b))
        assert not k.ask()['jobs'] and k.ask()['menu'][0]['stock']==6
        print('Two simultaneous acceptances, two distinct riders. Replay safe, other kitchen denied, both trips restored and delivered.')

        # Both online. Deliberately put the more recently used partner closer.
        for client in (r,partner):client.act('availability',online=True,version=client.ask()['version'])
        def point(lon):
            return dict(lat=28.6139,lon=lon,accuracy=8,at=int(time.time()*1000))
        a.ask('position',point(77.209),403)
        k.ask('tracking',status=403)
        far=r.ask('position',dict(start=True))['session']
        near=partner.ask('position',dict(start=True))['session']
        r.ask('position',dict(point(77.255),session=far))
        partner.ask('position',dict(point(77.209),session=near))
        cmd=offer(a)
        a.ask('decision',cmd)
        key=cmd['quote']
        step(k,'accept',key)
        assert not r.ask()['jobs'] and partner.ask()['jobs'][0]['id']==key
        assert a.ask('tracking')==dict(order=None)
        step(partner,'arrive',key)
        step(k,'ready',key)
        step(partner,'pickup',key)
        assert a.ask('tracking')==dict(order=None)
        time.sleep(2.1)
        assert partner.ask('position',dict(point(77.211),session=near))['shared']
        assert a.ask('tracking')==dict(order=None)
        time.sleep(2.1)
        assert partner.ask('position',dict(point(77.216),session=near,delivery=key))['shared']
        fix=a.ask('tracking')
        assert set(fix)=={'order','north','east','validSeconds','drop','route'} and fix['order']==key and fix['east']%100==0
        assert fix['route']['metres']>0 and fix['route']['minutes'][0]>=1
        assert b.ask('tracking')==dict(order=None)
        partner.ask('position',dict(stop=True,session=near))
        partner.ask('position',dict(point(77.212),session=near,delivery=key),409)
        newer=partner.ask('position',dict(start=True))['session']
        partner.ask('position',dict(stop=True,session=near),409)
        partner.ask('position',dict(stop=True,session=newer))
        print('Delayed uploads and superseded stop requests rejected.')
        assert a.ask('tracking')==dict(order=None)
        step(partner,'deliver',key)
        assert a.ask('tracking')==dict(order=None)
        print('Nearby assignment, post-pickup tracking, account isolation and withdrawal passed.')

        # An old arrival must never authorize the next partner's pickup.
        before=k.ask()['menu'][0]['stock']
        cmd=offer(a);key=cmd['quote']
        a.ask('decision',cmd)
        step(k,'accept',key)
        first,backup=(r,partner) if r.ask()['jobs'] else (partner,r)
        step(first,'arrive',key)
        step(k,'ready',key)
        old=first.ask()['jobs'][0]
        backup.ask('decision',dict(kind='release',order=key,revision=old['revision']),403)
        step(first,'release',key)
        assert not first.ask()['online'] and not first.ask()['jobs']
        first.ask('decision',dict(kind='pickup',order=key,revision=old['revision']),403)
        fresh=backup.ask()['jobs'][0]
        assert fresh['id']==key and fresh['replacement'] and fresh['actions']==['arrive','release']
        assert a.ask()['order']['replacement'] and k.ask()['jobs'][0]['replacement']
        backup.ask('decision',dict(kind='pickup',order=key,revision=fresh['revision']),409)
        step(backup,'release',key)
        assert not a.ask()['order']['assigned'] and k.ask()['jobs'][0]['stage']=='ready'
        first.act('availability',online=True,version=first.ask()['version'])
        step(first,'arrive',key)
        step(first,'pickup',key)
        first.ask('decision',dict(kind='release',order=key,revision=first.ask()['jobs'][0]['revision']),409)
        step(first,'deliver',key)
        assert k.ask()['menu'][0]['stock']==before-1
        assert a.ask()['order']['stage']=='delivered'
        print('Release, automatic replacement, fresh arrival, waiting and pickup protection passed.')
