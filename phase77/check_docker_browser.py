"""Run the actual role UIs on a fresh disposable Docker project. Stop it after the exercise."""
from pathlib import Path
import subprocess,sys,json,os,secrets
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'phase75'))
from cluster import configure

def check():
    # Use a private loopback deployment independent from the normal shop.
    (HERE.parent/"rendered").mkdir(exist_ok=True)
    compose=configure('tiffin-ui-'+secrets.token_hex(5))
    os.environ.update(EXTERNAL_BASE='2871',SHOP_MODE='local',SHOP_HOST='127.0.0.1')
    def control(*args):
        return subprocess.run(compose+list(args),capture_output=True,check=True,text=True).stdout
    try:
        control('up','-d','--wait','--wait-timeout','120')
        codes=json.loads(control('exec','-T','api','cat','/operator/invitations'))
        payload=dict(automatic=True,urls=['http://127.0.0.1:'+str(port)+'/' for port in (28711,28712,28713)],
                     secret=secrets.token_hex(14),invites=[None,codes['Bowl House'],codes['Partner 1']])
        subprocess.run(['node',str(HERE.parent/'phase65/handoff.cjs')],input=json.dumps(payload),text=True,check=True,timeout=150)
    finally:
        # This random project is created only for this call. Never remove user shop volumes.
        control('down','--volumes')
if __name__=='__main__':check()

