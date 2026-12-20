from itertools import permutations
from random import Random
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase87'))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'phase82'))
from allocation import solve,assign,travel,dispatch_slack
assert dispatch_slack(600,2,False)==300
assert dispatch_slack(600,3,False)==dispatch_slack(600,0,True)==600
rng=Random(830)
for _ in range(500):
    m=rng.randint(1,7)
    n=rng.randint(1,m)
    cost=[[rng.randrange(100) for _ in range(m)] for i in range(n)]
    def total(p):return sum(cost[i][j] for i,j in enumerate(p))
    answer=solve(cost)
    assert len(set(answer))==n and total(answer)==min(map(total,permutations(range(m),n)))
assert solve([[3,4],[1,30]])==[1,0]
free=['old','new']
assert assign(free,{},[(0,0,0)])==['old']
assert assign(free,dict(new=(0,0,15)),[(0,0,0)])==['new']
assert assign(free,dict(new=(0,0,10),old=(0,0,10)),[(0,0,5)])==['old']
assert assign(free,dict(new=(0,0,10),old=(1000,0,10)),[(0,0,900),(0,0,0)])==['old','new']
assert travel(3000,0,0,0)[1]=='approximate'
print('500 exhaustive cost checks, greedy trap, GPS loss, fairness, preparation slack passed')
