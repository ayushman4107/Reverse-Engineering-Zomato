"""HTTP tests with disposable users and a separate store."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import json,secrets
from backend.auth.accounts import Directory,transaction,TTL
from backend.api.portals import portals
from backend.storage.resume import saved,StoreError

def request(base,path,body=None,token='',status=200):
    req=Request(base+path,None if body is None else json.dumps(body).encode(),
                {'Origin':base[:-1],'Content-Type':'application/json','Authorization':'Bearer '+token})
    try:resp=urlopen(req,timeout=12)
    except HTTPError as e:resp=e
    with resp:
        data=json.load(resp)
        assert resp.status==status,(path,resp.status,data.get('error') if isinstance(data,dict) else None)
        return data

def check():
    now=[0]
    creds={'username':'arya','password':secrets.token_hex(12)}
    with TemporaryDirectory() as tmp:
        root=Path(tmp)/'store'
        with saved(root,accounts=True) as market:
            auth=Directory(market,lambda:now[0])
            with portals(market,auth) as urls:
                a,k,r=(urls[x] for x in ('customer','restaurant','rider'))
                assert all('#' not in url for url in urls.values())
                request(a,'state',status=401)
                request(a,'register',dict(creds,name='Arya',role='restaurant'),status=400)
                request(k,'register',dict(creds,name='Chef',invite='invalid'),status=403)
                request(r,'register',dict(creds,name='Rider',invite=auth.invites['restaurant',1]),status=403)
                customer=request(a,'register',dict(creds,name='Arya'))['token']
                request(k,'state',token=customer,status=401)
                request(a,'login',dict(creds,password=secrets.token_hex(12)),status=401)
                request(k,'login',creds,status=401)
                second=request(a,'login',creds)['token']
                def action(url,token,**cmd):
                    return request(url,'decision',cmd,token)
                action(a,customer,kind='edit',outlet=1,sku='main',qty=1,switch=False,revision=0)
                state=request(a,'state',token=second)
                assert state['cart']['items']=={'main':1} and state['name']=='Arya'
                another=request(a,'register',dict(creds,username='other',name='Other'))['token']
                assert not request(a,'state',token=another)['cart']['items']
                code=auth.invites['restaurant',1]
                def staff(user):
                    try:return request(k,'register',dict(creds,name='Chef',username=user,invite=code))['token']
                    except AssertionError as err:
                        if err.args[0][1] not in (403,409):raise
                with ThreadPoolExecutor(2) as pool:
                    winners=[v for v in pool.map(staff,['chef1','chef2']) if v]
                assert len(winners)==1
                chef=winners[0]
                rider=request(r,'register',dict(creds,name='Partner',invite=auth.invites['rider','R']))['token']
                off=request(r,'state',token=rider)
                action(r,rider,kind='availability',online=True,version=off['version'])
                key=action(a,customer,kind='review',revision=1)['offer']['key']
                action(a,customer,kind='buy',revision=1,quote=key)
                request(a,'decision',dict(kind='accept',order=key,revision=1),customer,403)
                assert not request(a,'state',token=another)['history']
                for rev,(url,actor,kind) in enumerate([(k,chef,'accept'),(r,rider,'assign'),(r,rider,'arrive'),(k,chef,'ready'),(r,rider,'pickup'),(r,rider,'deliver')],1):
                    action(url,actor,kind=kind,revision=rev,order=key)
                request(a,'logout',{},customer)
                request(a,'state',token=customer,status=401)
                request(a,'state',token=second)
                third=request(a,'login',creds)['token']
                request(a,'logout-all',{},second)
                for token in (second,third):request(a,'me',token=token,status=401)
                request(a,'me',token=another)
                now[0]+=TTL
                request(a,'state',token=another,status=401)
                previous=request(a,'login',creds)['token']
                with transaction(market.db,False) as c:
                    assert c.execute('SELECT count(DISTINCT verifier) FROM members').fetchone()[0]==4
        try:
            with saved(root):raise AssertionError('old launcher opened protected store')
        except StoreError as err:assert 'account launcher' in str(err)
        with saved(root,accounts=True) as market:
            auth=Directory(market)
            assert ('restaurant',1) not in auth.invites
            with portals(market,auth) as urls:
                a=urls['customer']
                request(a,'me',token=previous,status=401)
                fresh=request(a,'login',creds)['token']
                receipt=request(a,'state',token=fresh)['order']
                assert receipt['id']==key and receipt['stage']=='delivered'
    return dict(accounts=4,staff_claims=2,claims_accepted=1,delivered_after_restart=True,session_revocation=True)

if __name__=='__main__':
    result=check()
    print(result)
