"""Start the shared edition. Build from a file allowlist, never from account data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,os,shutil,subprocess,sys,secrets,ipaddress
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
from tools.runtime import image_files

def build():
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        names=image_files()
        for name in set(names):
            path=ROOT/name
            if path.resolve()!=path or not path.is_file():raise ValueError(name)
            target=folder/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,target)
        shutil.copyfile(ROOT/'infrastructure/Dockerfile',folder/'Dockerfile')
        subprocess.run(['docker','build','--tag','tiffin-shared:1.1.0',tmp],check=True)

def configure(project):
    base=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'TiffinLane'/project
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    secret=base/'db.txt'
    if not secret.exists():
        with secret.open('x') as f:f.write(secrets.token_hex(32))
    os.environ['SHOP_SECRET']=str(secret.resolve())
    return ['docker','compose','-f',str(ROOT/'infrastructure/compose.yaml'),'-p',project]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['build','up','down','status','codes','restart','trust','probe'])
    p.add_argument('--lan',metavar='PRIVATE_IPV4')
    p.add_argument('--test',action='store_true')
    args=p.parse_args()
    if args.command=='build':return build()
    project='tiffin-test75' if args.test else 'tiffin-shared'
    compose=configure(project)
    host='127.0.0.1'
    if args.lan:
        ip=ipaddress.IPv4Address(args.lan)
        if not any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            p.error('Enter an IPv4 address on a trusted private LAN')
        host=str(ip)
    os.environ['EXTERNAL_BASE']='1871' if args.test else '871'
    os.environ.update(SHOP_HOST=host,SHOP_MODE='lan' if args.lan else 'test' if args.test else 'local')
    def run(*args,**kw):return subprocess.run(compose+list(args),check=True,**kw)
    if args.command=='up':
        run('up','-d','--wait','--wait-timeout','120')
        for i,role in enumerate(('Customer','Restaurant','Delivery partner')):
            print(role,('https' if args.lan or args.test else 'http')+'://'+host+':'+str((18711 if args.test else 8711)+i)+'/')
    if args.command=='status':run('ps')
    if args.command=='down':run('down')
    if args.command=='codes':run('exec','-T','api','cat','/operator/invitations')
    if args.command=='restart':run('restart','api')
    if args.command=='trust':
        import hashlib
        cert=run('exec','-T','api','cat','/store/ca.crt',capture_output=True).stdout
        (ROOT/'Tiffin-Lane-Study.crt').write_bytes(cert)
        import ssl
        print('Certificate SHA-256',hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.decode())).hexdigest())
    if args.command=='probe':
        if not args.test:p.error('Use a test deployment')
        from tests.integration.probe import check
        check(compose)
if __name__=='__main__':main()
