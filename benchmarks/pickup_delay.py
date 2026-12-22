"""Local Tiffin Lane sensitivity experiment. Run python -m benchmarks.pickup_delay.
Both assignments use the same orders and riders. The only change is an
artificial delay added to one kitchen estimate. No Zomato data or requests.
"""
from functools import lru_cache
from random import Random
from statistics import mean
from backend.dispatch import allocation

def simulate(seed=20261222, batches=2000):
    rng = Random(seed)
    def point():
        return (rng.randrange(-10, 11)*100, rng.randrange(-10, 11)*100)
    delays = [0, 120, 300, 600, 900]
    values = {d: [] for d in delays}
    for _ in range(batches):
        pos = [point(), point()]
        fixes = {i: (*p, 20) for i, p in enumerate(pos)}
        jobs = [(*point(), rng.choice([0, 120, 600, 900])) for _ in pos]
        # Independent grid as in benchmarks/stress.py. Freeze actual times across policies.
        actual = [[max(p, (abs(x-a)+abs(y-b))/rng.uniform(2,5)+rng.uniform(0,60))
                   for a,b in pos] for x,y,p in jobs]
        k = rng.randrange(2)
        def policy(d):
            return allocation.assign([0,1],fixes,[(x,y,p+(d if i==k else 0))
                                                    for i,(x,y,p) in enumerate(jobs)])
        clean = policy(0)
        for d in delays:
            candidate = policy(d)
            delta = mean(actual[i][candidate[i]]-actual[i][clean[i]] for i in range(2))
            values[d].append((candidate!=clean,delta))
    print('delay_s,batches,changed,slower,faster,tied,mean_extra_seconds_per_order')
    for d,rows in values.items():
        delta = [t for _,t in rows]
        print(d,batches,sum(c for c,_ in rows),sum(t>0 for t in delta),
              sum(t<0 for t in delta),sum(t==0 for t in delta),round(mean(delta),3),sep=',')
if __name__=='__main__':
    allocation.travel = lru_cache(maxsize=20000)(allocation.travel)
    simulate()
