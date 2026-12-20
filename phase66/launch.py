"""Start one local market per folder. Additional shortcuts join that market."""
from pathlib import Path
from tempfile import gettempdir
from contextlib import ExitStack
from urllib.request import urlopen
import argparse,hashlib,json,os,re,sys,time,webbrowser
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'phase65'))
sys.path.insert(0,str(ROOT/'phase70'))
from accounts import Directory,STAFF
from portals import portals,saved

PROFILES={'Customer':'customer','Dev':'customer','Bowl House':'restaurant',
          'Moon Kitchen':'restaurant','Garden Table':'restaurant','Restaurant':'restaurant',
          'Rider':'rider','Rider 2':'rider'}

def ready(link):
    if not re.fullmatch(r'http://127\.0\.0\.1:\d+/',link):return False
    try:
        with urlopen(link+'health',timeout=2) as result:
            return result.status==200
    except OSError:return False

def open_app(link):
    try:
        if webbrowser.open(link,new=2):return
    except OSError:pass
    print('Open privately in your browser',link)
    input('Press Enter after opening the link.')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('profile',choices=PROFILES,default='Customer',nargs='?')
    parser.add_argument('--saved',action='store_true')
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.check:
        from check_accounts import check
        print(check())
        return
    import msvcrt
    key=hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:24]
    registry=Path(gettempdir())/('tiffin-accounts-'+key)
    registry.mkdir(mode=0o700,exist_ok=True)
    info=registry/'current.json'
    with (registry/'owner.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            for _ in range(40):
                try:data=json.loads(info.read_bytes())
                except (OSError,ValueError):time.sleep(.15);continue
                if ready(data['links'][args.profile]):
                    if args.saved and not data['saved']:
                        raise SystemExit('A temporary shop is running. Close it before starting a saved shop.')
                    open_app(data['links'][args.profile])
                    return
                time.sleep(.15)
            raise SystemExit('The market is starting or unavailable. Reopen the shortcut.')
        with ExitStack() as stack:
            market=stack.enter_context(saved(ROOT/'account-shop',accounts=True))
            directory=Directory(market)
            links=stack.enter_context(portals(market,directory))
            mapping={name:links[role] for name,role in PROFILES.items()}
            stage=registry/'starting.json'
            stage.write_text(json.dumps(dict(saved=True,links=mapping)))
            stage.replace(info)
            try:
                print('Tiffin Lane | Account shop | Keep this operator window private.')
                if directory.invites:
                    print('One-use invitations for new staff accounts. Unused codes change at restart.')
                    for key,code in directory.invites.items():print('  ',STAFF[key],code)
                print('Leave this window open. Double-click the other app shortcuts to join.')
                print('Press Ctrl+C to close the market.')
                open_app(mapping[args.profile])
                while True:time.sleep(.5)
            finally:info.unlink(missing_ok=True)
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
