"""Deliberately interrupt refresh acknowledgement in an isolated, disposable shop."""
from pathlib import Path
import json,os,secrets,sys,subprocess,time
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase88'))
from burst import ok,configure

def exercise(control):
    def sql(statement):
        return control('exec','-T','db','psql','-XAt','-v','ON_ERROR_STOP=1','-U','postgres','-d','tiffin','-c',statement).strip()
    def wait_for(test):
        for _ in range(100):
            if test():return
            time.sleep(.2)
        raise AssertionError('Timed out awaiting recovery')
    codes=json.loads(control('exec','-T','api','cat','/operator/invitations'))
    login=dict(username='kitchen-test',password=secrets.token_hex(15))
    kitchen=ok('','register',dict(login,name='Kitchen',invite=codes['Bowl House']),28712)['token']
    buyer=ok('','register',dict(username='delivery-test',name='Buyer',password=secrets.token_hex(16)))['token']
    rev=ok(buyer)['cart']['revision']
    rev=ok(buyer,'decision',dict(kind='edit',revision=rev,outlet=1,sku='main',qty=1,switch=False))['current']['cart']['revision']
    quote=ok(buyer,'decision',dict(kind='review',revision=rev))['offer']['key']
    # Only the disposable database has this fault. The sequence proves a delete was attempted.
    sql("""CREATE SEQUENCE attempts;
        CREATE FUNCTION interrupt_ack() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM nextval('attempts'); RAISE EXCEPTION 'test acknowledgement interruption'; END $$;
        CREATE TRIGGER stall BEFORE DELETE ON refresh_queue FOR EACH ROW EXECUTE FUNCTION interrupt_ack()""")
    ok(buyer,'decision',dict(kind='buy',quote=quote,revision=rev))
    wait_for(lambda:sql('SELECT is_called FROM attempts')=='t')
    control('stop','api')
    pending=int(sql('SELECT count(*) FROM refresh_queue'))
    assert pending>=1
    sql('DROP TRIGGER stall ON refresh_queue')
    control('up','-d','--wait','--wait-timeout','90','api')
    wait_for(lambda:sql('SELECT count(*) FROM refresh_queue')=='0')
    kitchen=ok('','login',login,28712)['token']
    view=ok(kitchen,'state',None,28712)
    assert [j['id'] for j in view['jobs']]==[quote]
    assert sql("SELECT count(*) FROM ledger WHERE kind='capture'")=='1'
    assert sql("SELECT count(*) FROM orders WHERE stage='placed'")=='1'
    assert sql("SELECT stock FROM dishes WHERE outlet=1 AND sku='main'")=='2'
    print('Recovery:',pending,'pending before restart, 0 after. Single charge, ticket and stock deduction.')

def isolated(test):
    with TemporaryDirectory() as temp:
        os.environ.update(LOCALAPPDATA=temp,EXTERNAL_BASE='2871',SHOP_MODE='local',SHOP_HOST='127.0.0.1')
        compose=configure('tiffin-recovery-'+secrets.token_hex(6))
        def control(*args):return subprocess.check_output(compose+list(args),text=True)
        try:
            control('up','-d','--wait','--wait-timeout','120')
            test(control)
        finally:control('down','--volumes')

if __name__=='__main__':isolated(exercise)
