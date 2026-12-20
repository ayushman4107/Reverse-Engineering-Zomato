import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase130'))
from check import receipt
from ranking import rank

m=[dict(id=i,menu=[dict(sku='main')]) for i in [2,5,1]]
h=[receipt(1)]
both=[(u,k) for u in range(3) for k in [1,2]]
def ids(*args):return [r['id'] for r in rank(m,*args)]
assert ids([],[])==[2,5,1]
assert ids(h,[])==[1,5,2]
assert ids([receipt(1,s=1)],both)[-1]==1
assert ids(h,both*4,'collaborative')[0]==2
assert all(r['weight']==0 for r in rank(m,h,both[:4]*5,'collaborative'))
assert ids([],[(i,5) for i in range(3)])[0]==5
assert ids([receipt(1,4)],[(i,4) for i in range(10)])==[2,5,1]
print('Cold start, overlap, support, eligibility, repeat and negative feedback passed')
