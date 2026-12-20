"""Throwaway loopback shop. Exercise real HTTP and compare committed rows."""
import json,os,secrets,subprocess,sys,time,urllib.request,urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from tempfile import TemporaryDirectory
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase75'))
from cluster import configure

def ask(token='',path='state',body=None,port=28711):
    url='http://127.0.0.1:'+str(port)
    req=urllib.request.Request(url+'/'+path,None if body is None else json.dumps(body).encode(),
        headers={'Origin':url,'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    try:reply=urllib.request.urlopen(req,timeout=15)
    except urllib.error.HTTPError as exc:reply=exc
    with reply:return reply.status,json.load(reply)

def ok(*args):
    status,result=ask(*args)
    if status!=200:raise AssertionError((status,result.get('error')))
    return result

def run(control,N=32,streams_count=24):
    import math
    stocks=(N+16,11 if N==32 else 17)
    total=N+stocks[1]
    import gzip
    url='http://127.0.0.1:28711/delhi.json'
    with urllib.request.urlopen(url,timeout=8) as reply:raw=reply.read()
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Accept-Encoding':'gzip'}),timeout=8) as reply:
        packed=reply.read()
        assert reply.headers['Content-Encoding']=='gzip' and gzip.decompress(packed)==raw
    print('Street bytes',len(raw),len(packed))
    codes=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    def register(i):
        data=dict(username='test-'+str(i),password=secrets.token_hex(16),name='Sample')
        if i<0:data['invite']=codes['Bowl House']
        return ok('','register',data,28712 if i<0 else 28711)['token']
    staff=register(-1)
    def kitchen(action=None):
        return ok(staff,'decision' if action else 'state',action,28712)
    # Respect the normal 40 attempts per minute limit.
    with ThreadPoolExecutor(2) as pool:
        tokens=list(pool.map(register,range(min(36,N+1))))
        if N+1>36:
            time.sleep(61)
            tokens.extend(pool.map(register,range(36,N+1)))
    spectator=tokens.pop()
    def offer(t):
        rev=ok(t)['cart']['revision']
        rev=ok(t,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
        key=ok(t,'decision',dict(kind='review',revision=rev))['offer']['key']
        return (t,dict(kind='buy',quote=key,revision=rev))
    def purchase(pair):
        t,cmd=pair
        barrier.wait(timeout=15)
        start=time.perf_counter()
        status,data=ask(t,'decision',cmd)
        if status==200:
            order=data['current']['order']
            assert order['id']==cmd['quote'] and order['payment']=='paid'
        else:
            prior=data['current']['order']
            assert status==409 and prior['id']!=cmd['quote'] and prior['payment']=='refunded',status
        return status,round((time.perf_counter()-start)*1000),cmd['quote']
    # Hold all the streaming slots while real checkouts run on regular workers.
    streams=[]
    for token in tokens[:streams_count]:
        stream=urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:28711/events',
            headers={'Authorization':'Bearer '+token}),timeout=10)
        assert stream.readline()==b'data: refresh\n'
        streams.append(stream)
    if streams_count==64:assert ask(spectator,'events')[0]==503
    for stock in stocks:
        if stock==stocks[1] and N==64:
            stats=control('exec','-T','cache','redis-cli','info','stats')
            hits=int(next(l.split(':')[1] for l in stats.splitlines() if l.startswith('keyspace_hits:')))
            assert hits>0
            print('Cache hits',hits)
            control('stop','cache')
        dish=kitchen()['menu'][0]
        kitchen(dict(kind='menu',sku='main',stock=stock,previousStock=dish['stock'],price=dish['price'],active=True,version=dish['version']))
        def drained():
            for _ in range(40):
                if control('exec','-T','db','psql','-At','-U','postgres','-d','tiffin','-c','select count(*) from refresh_queue').strip()=='0':return
                time.sleep(.05)
            raise AssertionError('Notification backlog')
        drained()
        before=ok(spectator,'revision')
        barrier=Barrier(N)
        with ThreadPoolExecutor(N) as pool:
            offers=list(pool.map(offer,tokens))
            results=list(pool.map(purchase,offers))
        successful={key for code,_,key in results if code==200}
        state=kitchen()
        assert len(successful)==min(N,stock) and state['menu'][0]['stock']==max(0,stock-N)
        assert successful=={job['id'] for job in state['jobs']} and not ok(spectator)['order']
        drained()
        assert (before==ok(spectator,'revision'))==(stock>N+3)
        latencies=sorted(ms for _,ms,_ in results)
        print(stock,'portions,',len(successful),'sales, median ms',median(latencies),'p95',latencies[math.ceil(.95*N)-1],'max',latencies[-1])
        for job in state['jobs']:
            kitchen(dict(kind='refuse',order=job['id'],revision=job['revision']))
        assert kitchen()['menu'][0]['stock']==stock
    for stream in streams:stream.close()
    rows=control('exec','-T','db','psql','-At','-U','postgres','-d','tiffin','-c',
        "SELECT count(*),count(*) FILTER(WHERE payment='refunded'),(SELECT sum(amount) FROM ledger),(SELECT count(*) FROM ledger) FROM sales")
    assert rows.strip()==f'{total}|{total}|0|{total*2}',rows
    print('All receipts reconciled and all portions restored.')

def main(n=32,streams=24):
    with TemporaryDirectory() as temp:
        os.environ.update(LOCALAPPDATA=temp,EXTERNAL_BASE='2871',SHOP_MODE='local',SHOP_HOST='127.0.0.1')
        compose=configure('tiffin-burst-'+secrets.token_hex(6))
        def control(*args):return subprocess.check_output(compose+list(args),text=True)
        try:
            control('up','-d','--wait','--wait-timeout','120')
            run(control,n,streams)
        finally:control('down','--volumes')

if __name__=='__main__':main()
