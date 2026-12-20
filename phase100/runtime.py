"""Shared edition build boundaries. Paths are relative to the study root."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase42'))
from release import FILES

def shared_files():
    names=[f for f in FILES if not f.endswith('.cmd') and '/check_' not in f]
    names+=['phase42/release.py','phase75/Dockerfile','phase75/compose.yaml','phase75/cluster.py',
            'phase75/health.py','phase75/members.py','phase75/service.py','phase75/probe.py',
            'phase76/start.py','phase76/phones.py','phase76/transport.py','phase78/commerce.py','phase78/commerce.sql','phase78/rules.sql','phase79/dispatch.py','phase80/live.py','phase80/stream.js','phase82/geo.py','phase83/gps.js','phase83/progress.js','phase83/tracking.py','phase86/Attribution.md','phase86/map.js','phase86/map.css','phase86/delhi.json','phase87/roads.py','phase90/relay.py','phase91/menus_cache.py','phase97/presence.py','phase98/prep.sql','phase99/worker.py']
    names.extend(['phase133/arrival_window.py','phase132/allocation.py','phase130/signals.py','phase131/ranking.py','phase100/runtime.py','phase101/distributed.py','phase120/operations.sql','phase101/nginx.conf','phase101/lab.yaml','phase104/demo.py','phase104/dashboard.html'])
    assert len(names)==len(set(names))
    for name in names:
        path=ROOT/name
        if not path.is_file() or path.resolve()!=path or not path.is_relative_to(ROOT):
            raise ValueError(name)
    return names

def image_files():
    host={'phase42/release.py','phase75/Dockerfile','phase75/compose.yaml','phase75/cluster.py',
          'phase75/probe.py','phase76/start.py','phase76/phones.py','phase100/runtime.py','phase101/nginx.conf','phase101/lab.yaml','phase104/demo.py','phase104/dashboard.html'}
    return sorted(set(shared_files())-host)

if __name__=='__main__':
    files=image_files()
    print(len(shared_files()),'release sources,',len(files),'image files')
    for suffix in sorted(set(Path(f).suffix for f in files)):
        print(suffix,sum(f.endswith(suffix) for f in files))
