"""Exercise real HTTP boundaries and competing delivery claims."""
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from backend.api.portals import Market,portals

def call(link,cmd=None,expected=(200,),path=None):
    url,token=link.split('#')
    headers={'Origin':url[:-1],'Authorization':'Bearer '+token,'Content-Type':'application/json'}
    req=Request(url+(path or ('decision' if cmd else 'state')),json.dumps(cmd).encode() if cmd else None,headers)
    try:resp=urlopen(req,timeout=5)
    except HTTPError as e:resp=e
    with resp:
        data=json.load(resp)
        assert resp.status in expected,(resp.status,data)
        return data

def check():
    with TemporaryDirectory() as tmp,portals(Market(Path(tmp),customers=64)) as links:
        a,b,k,other,r,s=[links[x] for x in [('customer',0),('customer',63),('restaurant',1),('restaurant',2),('rider','R'),('rider','R1')]]
        assert len({link.split('#')[0] for link in (a,k,r)})==3
        assert call(b)['name']=='Guest 64'
        for link in (a,k,r):
            call(link.split('#')[0]+'#',expected=(403,))
            call(link,path='options',expected=(404,))
            call(link,path='demo/dev/state',expected=(404,))
        call(k.split('#')[0]+'#'+a.split('#')[1],expected=(403,))
        for link in (r,k):
            call(link,dict(kind='edit'),(403,))
            call(link,dict(quote='0'*32),(403,),'receipt')
        def buy():
            rev=call(a)['cart']['revision']
            call(a,dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))
            key=call(a,dict(kind='review',revision=rev+1))['offer']['key']
            order=call(a,dict(kind='buy',revision=rev+1,quote=key))['current']['order']
            assert order['stage']=='placed' and 'next' not in order
            return key
        def send(link,kind,rev,codes=(200,)):
            return call(link,dict(kind=kind,revision=rev,order=key),codes)
        def revisions():return [call(link,path='revision') for link in (a,b,k,other,r,s)]
        before=revisions()
        key=buy()
        after=revisions()
        assert [x!=y for x,y in zip(before,after)]==[True,False,True,False,True,True]
        assert not call(b)['history'] and not call(other)['jobs'] and not call(r)['jobs']
        for action in ('advance','assign','accept','refuse','ready','arrive','pickup','deliver'):
            send(a,action,1,(403,))
        send(a,'check',1,(409,))
        send(b,'cancel',1,(409,))
        send(other,'accept',1,(403,))
        send(k,'deliver',1,(403,))
        send(r,'accept',1,(403,))
        assert call(a)['order']['stage']=='placed'
        send(k,'accept',1)
        send(k,'ready',1,(409,))
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda link:send(link,'assign',2,(200,409,403)),(r,s)))
        assert sum('error' not in result for result in results)==1
        if 'error' in results[0]:r,s=s,r
        assert not call(s)['jobs']
        send(s,'arrive',3,(403,))
        send(r,'arrive',3)
        send(r,'pickup',4,(409,))
        send(k,'ready',4)
        send(r,'pickup',5)
        send(r,'deliver',6)
        assert call(a)['order']['stage']=='delivered'
        key=buy()
        send(k,'accept',1)
        send(k,'ready',2)
        send(s,'assign',3)
        send(s,'pickup',4,(409,))
        send(s,'arrive',4)
        send(s,'pickup',5)
        send(s,'deliver',6)
        key=buy()
        send(k,'refuse',1)
        assert call(a)['order']['net']==0 and call(a)['order']['stage']=='refused'
        key=buy()
        send(a,'cancel',1)
        send(a,'check',2,(409,))
        assert call(a)['order']['net']==0 and not call(k)['jobs']
        return dict(origins=3,customer_staff_commands_blocked=8,simultaneous_claims=2,winners=1,delivered=2,refunds=2)
if __name__=='__main__':
    result=check()
    print(result)
