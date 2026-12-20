"""Build only the independently written market, from an explicit list."""
from pathlib import Path
import hashlib,json,subprocess,sys,tempfile,zipfile

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'Tiffin-Lane.zip'
FILES="""
phase04/checkout_lab.py phase06/orders.py phase06/001.sql phase10/shop.py phase10/002.sql
phase11/provider.py phase11/001.sql phase12/handoff.py phase12/003.sql
phase13/customer.py phase13/004.sql phase14/search.py phase14/005.sql
phase19/session.py phase20/server.py phase26/stock.py phase26/006.sql
phase30/market.py phase30/007.sql phase31/grouped.py phase33/basket.py phase33/008.sql
phase65/portals.py phase65/check_roles.py phase65/trip.js phase65/session.js
phase65/work.css phase65/work.js phase65/restaurant.html phase65/rider.html
phase34/lab.js phase34/index.html phase34/market.css phase34/market.js phase34/app.py
phase35/resume.py phase38/repeat_meal.py phase40/discovery.py""".split()
FILES.extend(['phase66/'+name for name in ('launch.py','dishes.png','customer.html','shop.js','shop.css','restaurant.js','rider.js')])
FILES.extend(['phase71/catalog.py','phase72/shifts.py'])
FILES.extend(['Customer.cmd','Restaurant.cmd','Delivery Partner.cmd'])
FILES.extend(['phase70/'+name for name in ('accounts.py','check_accounts.py','login.js','login.html','login.css','session.js')])
GUIDE="""# Tiffin Lane | Local account edition

Extract the whole ZIP to one writable folder. Windows launchers use the local Codex Python runtime or Python 3.12 with SQLite R*Tree and scrypt. Keep the first console window open. The three shortcuts use one shop in account-shop. Keep that folder private and together when moving your installation. Older demos and their orders stay separate.

1. Open Customer.cmd and choose Create an account. Use a fictional name, a username of 3 to 32 letters, digits, underscores, dots or hyphens, and a unique test passphrase of 12 to 128 characters.
2. Open Restaurant.cmd. For first registration enter the Bowl House invitation printed in the first console window. Register a separate account for each kitchen. Open Delivery Partner.cmd and use a Partner invitation there. Invitations are for one registration and unused codes change at restart. Keep the operator console private.
3. Order from Bowl House. Accept the ticket as the restaurant, choose Go online as the rider, take the delivery, record arrival, mark the meal ready, then collect and deliver. Other customers register through Customer.cmd. Account menus offer sign-out for one tab or every session of that account.
4. Use Menu & stock on the restaurant account to edit a dish, pause sales or replenish portions. Refresh customer menus to see changes. Going offline stops new offers. An interrupted trip remains assigned when the service reopens.
5. Stop the service with Ctrl+C. Next time sign in with the same credentials. Sessions last at most eight hours and stop with the service. There is no password reset. Local data, simulated money and delivery zones are for study only. The operator has access to the database. Use only invented details and never reuse a real password.

"""
TEST="""import sys,json,tempfile,pathlib,urllib.request as web
sys.path.insert(0,str(pathlib.Path('phase70').resolve()))
from check_accounts import check as check_identity
print(check_identity())
from check_roles import check
print(check())
from resume import saved,serve
with tempfile.TemporaryDirectory() as tmp:
 with saved(tmp) as room,serve(room=room) as url:
  for path in ('/','/market.css','/market.js','/state'):
   with web.urlopen(url+path,timeout=5) as response:
    assert response.status==200 and response.read()
  def send(kind,rev,**kw):
   req=web.Request(url+'/decision',json.dumps(dict(kind=kind,revision=rev,**kw)).encode(),
       headers={'Origin':url,'Content-Type':'application/json'})
   with web.urlopen(req,timeout=5) as reply:return json.load(reply)
  send('edit',0,outlet=1,sku='main',qty=1,switch=False)
  key=send('review',1)['offer']['key']
  send('buy',1,quote=key)
  for n in range(1,7):send('advance',n,order=key)
 with saved(tmp) as room:
  assert room.snapshot()['suggestions']['familiar'][0]['count']==1
  result=room.apply(dict(kind='repeat',revision=2,order=key,replace=False))
  assert result['comparison']==dict(previous=23000,estimate=23000)
  assert len(result['current']['history'])==1
print('Extracted market passed HTTP, checkout, delivery, restart, ranking and repeat')
"""

def build():
    data={'README.md':GUIDE.encode()}
    for name in FILES:
        p=ROOT/name
        if p.is_symlink() or not p.resolve().is_relative_to(ROOT):raise ValueError(name)
        raw=p.read_bytes()
        if name=='phase66/dishes.png':
            if not raw.startswith(b'\x89PNG'):raise ValueError('Invalid dish image')
            data[name]=raw
            continue
        text=raw.decode('utf8').lower()
        if any(token in text for token in ('zomato','.apk','.smali','https://','data:image/')):
            raise ValueError('Review source before shipping '+name)
        data[name]=raw
    digest={k:hashlib.sha256(v).hexdigest() for k,v in data.items()}
    data['SHA256.json']=json.dumps(digest,sort_keys=True,indent=2).encode()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        tmp=Path(tmp)
        candidate=tmp/'candidate.zip'
        with zipfile.ZipFile(candidate,'w') as out:
            for name,body in sorted(data.items()):
                info=zipfile.ZipInfo('Tiffin-Lane/'+name)
                out.writestr(info,body,compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(candidate) as z:
            if z.testzip():raise ValueError('Broken ZIP')
            z.extractall(tmp)
        folder=tmp/'Tiffin-Lane'
        for k,v in digest.items():
            if hashlib.sha256((folder/k).read_bytes()).hexdigest()!=v:raise ValueError(k)
        subprocess.run([sys.executable,'-I','-B','-c',TEST],cwd=folder,check=True,timeout=60)
        candidate.replace(OUTPUT)
    print(len(data),'files',hashlib.sha256(OUTPUT.read_bytes()).hexdigest())
if __name__=='__main__':build()

