"""Interactive USB helper for Tiffin Lane study APKs. Never removes an installed app."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,urllib.request
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase76'))
from phones import choose
ROLES={'Customer':('customer',8711),'Kitchen':('restaurant',8712),'Rider':('rider',8713)}

def launch(adb,serial,label,install,run=subprocess.run):
    role,port=ROLES[label]
    prefix=[adb,'-s',serial]
    target='tcp:'+str(port)
    listing=run(prefix+['reverse','--list'],capture_output=True,text=True,check=True).stdout
    existing=[row.split()[-1] for row in listing.splitlines() if len(row.split())>=2 and row.split()[-2]==target]
    if existing and existing!=[target]:raise SystemExit('Another app is using that phone port.')
    if install:
        apk=ROOT/'Android-demo'/('Tiffin-'+label+'.apk')
        hashes=json.loads((apk.parent/'hashes.json').read_text())
        if hashlib.sha256(apk.read_bytes()).hexdigest()!=hashes[apk.name]:raise SystemExit('APK checksum mismatch.')
        run(prefix+['install','-r',str(apk)],check=True)
    if not existing:run(prefix+['reverse','--no-rebind',target,target],check=True)
    opened=run(prefix+['shell','am','start','-W','-n','study.tiffin.'+role+'/study.tiffin.Lane'],
               capture_output=True,text=True,check=True)
    if 'Status: ok' not in opened.stdout:
        raise SystemExit('Android could not confirm startup. Check installation and the phone screen.')

def main():
    adb=shutil.which('adb') or next((str(p) for p in [ROOT/'platform-tools/adb.exe',ROOT.parent/'platform-tools/adb.exe'] if p.is_file()),None)
    if not adb:raise SystemExit('Put Android platform-tools beside the extracted folder or add adb to PATH.')
    output=subprocess.check_output([adb,'devices','-l'],text=True)
    devices=[s.split()[0] for s in output.splitlines() if len(s.split())>=2 and s.split()[1]=='device' and ':' not in s.split()[0]]
    if not devices:raise SystemExit('No authorized USB phone. Check USB debugging and the phone confirmation.')
    serial=choose(devices,'Choose a phone')
    label=choose(list(ROLES),'Choose a role')
    role,port=ROLES[label]
    try:
        with urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/health',timeout=3) as r:
            if json.load(r)['role']!=role:raise ValueError()
    except (OSError,ValueError,KeyError):
        raise SystemExit('Run Start Shared.cmd first. Use loopback mode.')
    action=choose(['Install this APK and open','Open already installed app'],'Choose the action for '+label+' on '+serial)
    launch(adb,serial,label,action.startswith('Install'))
    print('Keep this phone connected while using the shop.')
if __name__=='__main__':main()
