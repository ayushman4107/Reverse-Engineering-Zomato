"""Forward one role to a chosen USB-connected Android browser. No port is opened on Wi-Fi."""
from pathlib import Path
import json,shutil,subprocess,urllib.request

ROLES={'Customer':8711,'Restaurant':8712,'Delivery partner':8713}
def choose(items,title):
    print(title)
    for i,name in enumerate(items,1):print(i,name)
    while True:
        answer=input('Number (or q to cancel): ').strip()
        if answer.lower()=='q':raise SystemExit()
        if answer.isdecimal() and 1<=int(answer)<=len(items):return items[int(answer)-1]

def attach(adb,device,port,run=subprocess.run):
    target=f'tcp:{port}'
    prefix=[adb,'-s',device]
    listing=run(prefix+['reverse','--list'],capture_output=True,text=True,check=True).stdout
    existing=[line.split()[-1] for line in listing.splitlines() if len(line.split())>=2 and line.split()[-2]==target]
    if existing and existing!=[target]:raise SystemExit('That device port already belongs to another service.')
    if not existing:run(prefix+['reverse','--no-rebind',target,target],check=True)
    run(prefix+['shell','am','start','-a','android.intent.action.VIEW','-d',f'http://127.0.0.1:{port}/'],check=True)

def main():
    root=Path(__file__).resolve().parents[1]
    adb=shutil.which('adb') or next((str(p) for p in [root/'platform-tools/adb.exe',root.parent/'platform-tools/adb.exe'] if p.is_file()),None)
    if not adb:raise SystemExit('Install Android platform-tools on the PC or place platform-tools beside this folder.')
    output=subprocess.check_output([adb,'devices','-l'],text=True)
    devices=[line.split()[0] for line in output.splitlines() if len(line.split())>1 and line.split()[1]=='device' and ':' not in line.split()[0]]
    if not devices:raise SystemExit('No authorized Android device. Connect your test phone by USB, unlock it and authorize this PC.')
    device=choose(devices,'Select the connected test phone')
    role=choose(list(ROLES),'Select the app for this phone')
    port=ROLES[role]
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=3) as resp:
            assert json.load(resp)['role']==['customer','restaurant','rider'][port-8711]
    except Exception:raise SystemExit('Start the shared shop in USB mode first.')
    attach(adb,device,port)
    print('Keep the USB connection active while testing.')
if __name__=='__main__':main()
