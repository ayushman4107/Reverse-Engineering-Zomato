"""One shop, three role-bound origins, one PostgreSQL account authority."""
from pathlib import Path
from threading import Event
import sys,signal,json,os,ssl
ROOT=Path(__file__).resolve().parents[1]
from backend.auth.accounts import Directory,STAFF
from backend.api.portals import portals,saved
from backend.auth.members import Members
from backend.api.transport import Network
from backend.storage.commerce import shared
from backend.events import relay

def main():
    stop=Event()
    for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *_:stop.set())
    network=Network()
    from contextlib import ExitStack
    mode=os.environ.get('LAB_NODE')
    with ExitStack() as stack:
        members=stack.enter_context(Members())
        if mode:
            from backend.events.distributed import cluster,replica
            network.buyer_only=mode=='buyer'
            market=stack.enter_context((replica if network.buyer_only else shared)(members))
            directory=stack.enter_context(cluster(members,market))
        else:
            market=stack.enter_context(shared(members))
            directory=Directory(market,members=members)
        with portals(market,directory,network=network):
            if mode=='buyer':
                stop.wait()
                return
            stack.enter_context(relay.worker(market))
            path=Path('/operator/invitations')
            def publish():
                with directory.lock:
                    text=json.dumps({STAFF[k]:v for k,v in directory.invites.items()},indent=2)
                if not path.exists() or path.read_text()!=text:
                    stage=path.with_suffix('.tmp')
                    stage.write_text(text)
                    stage.replace(path)
            publish()
            print('Tiffin Lane ready. Three apps sharing PostgreSQL orders, inventory and accounts.',flush=True)
            while not stop.wait(2):
                market.positions.snapshot()
                from backend.dispatch import presence
                import logging
                try:presence.sweep(directory)
                except Exception:logging.exception('Presence sweep failed, will retry')
                publish()
if __name__=='__main__':main()
