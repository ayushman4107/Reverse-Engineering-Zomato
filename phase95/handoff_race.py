"""Two rider sessions make competing decisions on the same ready order."""
from pathlib import Path
import sys,json,secrets,os,subprocess
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase88'))
from burst import configure,ask,ok

def run(control,rounds=12):
    codes=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    kitchen,rider=28712,28713
    def create(i,port,invite=None):
        login=dict(username='testuser'+str(i),password=secrets.token_hex(16))
        data=dict(login,name='Tester')
        if invite:data['invite']=codes[invite]
        token=ok('','register',data,port)['token']
        if port==rider:return token,ok('','login',login,port)['token']
        return token
    a=create(0,28711)
    k=create(1,kitchen,'Bowl House')
    drivers=[create(2,rider,'Partner 1'),create(3,rider,'Partner 2')]
    dish=ok(k,'state',None,kitchen)['menu'][0]
    ok(k,'decision',dict(kind='menu',sku='main',stock=rounds,previousStock=dish['stock'],
                         price=dish['price'],version=dish['version'],active=True),kitchen)
    def state(token):return ok(token,'state',None,rider)
    def act(token,kind,port=rider):
        job=ok(token,'state',None,port)['jobs'][0]
        return ok(token,'decision',dict(kind=kind,revision=job['revision'],order=job['id']),port)
    counts=dict(pickup=0,release=0)
    for _ in range(rounds):
        for driver,_session in drivers:
            status=state(driver)
            if not status['online']:
                ok(driver,'decision',dict(kind='availability',online=True,version=status['version']),rider)
        rev=ok(a)['cart']['revision']
        rev=ok(a,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
        oid=ok(a,'decision',dict(kind='review',revision=rev))['offer']['key']
        ok(a,'decision',dict(kind='buy',quote=oid,revision=rev))
        act(k,'accept',kitchen)
        owner,backup=drivers if state(drivers[0][0])['jobs'] else drivers[::-1]
        act(owner[0],'arrive')
        act(k,'ready',kitchen)
        ticket=state(owner[0])['jobs'][0]
        assert ticket==state(owner[1])['jobs'][0] and ticket['id']==oid
        start=Barrier(2)
        def submit(i):
            kind=['pickup','release'][i]
            start.wait(timeout=5)
            return kind,ask(owner[i],'decision',dict(kind=kind,revision=ticket['revision'],order=oid),rider)[0]
        with ThreadPoolExecutor(2) as pool:outcomes=dict(pool.map(submit,[0,1]))
        winners=[name for name,code in outcomes.items() if code==200]
        assert len(winners)==1 and all(c in (200,403,409) for c in outcomes.values()),outcomes
        counts[winners[0]]+=1
        if winners[0]=='release':
            assert not state(owner[0])['jobs']
            replacement=state(backup[0])['jobs'][0]
            assert replacement['assignment']>ticket['assignment'] and 'pickup' not in replacement['actions']
            act(backup[0],'arrive')
            act(backup[0],'pickup')
            owner=backup
        assert state(owner[0])['jobs'][0]['actions']==['deliver']
        act(owner[0],'deliver')
        assert ok(a)['order']['stage']=='delivered'
    def sql(q):return control('exec','-T','db','psql','-U','postgres','-d','tiffin','-At','-c',q).strip()
    assert sql("SELECT count(*) FROM ledger WHERE kind='capture'")==str(rounds)
    assert sql("SELECT count(*) FROM orders WHERE stage='delivered'")==str(rounds)
    assert sql("SELECT stock FROM dishes WHERE sku='main' AND outlet=1")=='0'
    print('Competing actions',counts,'Delivered once',rounds)

if __name__=='__main__':
    with TemporaryDirectory() as temp:
        os.environ.update(LOCALAPPDATA=temp,EXTERNAL_BASE='2871',SHOP_MODE='local',SHOP_HOST='127.0.0.1')
        compose=configure('tiffin-handoff-'+secrets.token_hex(6))
        def control(*args):return subprocess.check_output(compose+list(args),text=True)
        try:
            control('up','-d','--wait','--wait-timeout','120')
            run(control)
        finally:control('down','--volumes')
