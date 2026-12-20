from pathlib import Path
import sys
for n in (82,87,132):sys.path.insert(0,str(Path(__file__).resolve().parents[1]/f'phase{n}'))
from arrival_window import estimate,forecast
assert forecast(420,120,180)[0]==forecast(120,420,180)[0]==690
assert forecast(0,0,10)[1]>=1
assert forecast(60,120,180,True)[2]>forecast(60,120,180)[2]
class Empty:
    def snapshot(self):return {}
r=dict(kx=0,ky=0,dx=600,dy=100,stage='ready',rider='X',silent=False,arrived=False,prep=None,checked=100)
assert estimate(r,Empty()) is None
r['arrived']=True
e=estimate(r,Empty())
assert e['low']<e['high'] and set(e)=={'low','high','rough','asOf'}
assert estimate(dict(r,silent=True),Empty()) is None
assert estimate(dict(r,stage='en_route'),Empty()) is None
print('Concurrent prep, uncertainty, missing GPS, arrival and expiry states passed')
