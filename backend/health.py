import json,ssl,os,urllib.request
tls=os.environ['SHOP_MODE']!='local'
ctx=ssl.create_default_context(cafile='/store/ca.crt') if tls else None
for i,role in enumerate(('customer','restaurant','rider')):
    url=('https' if tls else 'http')+'://127.0.0.1:'+str(8711+i)+'/health'
    with urllib.request.urlopen(url,timeout=1,context=ctx) as resp:
        if json.load(resp)['role']!=role:raise SystemExit(1)

