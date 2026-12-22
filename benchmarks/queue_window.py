"""Paired dispatch counterfactual. Run python -m benchmarks.queue_window.
Conditional cases: same kitchen, one older cooking A, one ready B, rider
at kitchen. Rider goes online again immediately. All times are seconds.
"""
from random import Random
from math import ceil
from statistics import mean
from csv import writer
from pathlib import Path

def compare(seed=411,n=10000):
    rng=Random(seed)
    rows=[]
    for _ in range(n):
        p=rng.choice([300,600,900,1200,1800])
        a,b=[rng.randint(120,600) for _ in range(2)]
        rows.append((p,a,b,rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-1,1)))
    yield ['scenario','policy','pairs','b_first','older_delayed','older_delay_gt_5m',
           'mean_saved_seconds_per_order','mean_B_saved_s','max_A_delay_s','mean_extra_travel_s_per_pair']
    for scenario,e,j,spare in [('exact',0,0,None),('bounded',300,.25,None),
                                 ('stress',600,.5,None),('second_rider_3min',300,.25,180)]:
        for policy in ['oldest','ready','guarded']:
            stats=[]
            for p,a,b,u,v,w in rows:
                actual=max(0,p+round(e*u))
                ta,tb=round(a*(1+j*v)),round(b*(1+j*w))
                # 90 s collection, 60 s doorstep service. Return to same kitchen.
                ra,rb=150+2*ta,150+2*tb
                # A first reserves rider until food is ready. If available, a
                # second rider starts at the same kitchen at t=180.
                wait_b=min(actual+ra,spare) if spare else actual+ra
                use_b=policy=='ready' or (policy=='guarded' and 150+2*ceil(1.25*b)<=p-300)
                delay=max(0,(min(rb,spare) if spare else rb)-actual) if use_b else 0
                gain=wait_b if use_b else 0
                # Stop at last drop. No second return required.
                extra=((tb if not spare or rb<spare else 0)-(ta if not spare or actual+ra<spare else 0)) if use_b else 0
                if policy=='guarded' and e<=300:assert delay==0
                stats.append((use_b,delay,gain,extra))
            used,d,g,travel_delta=zip(*stats)
            yield [scenario,policy,n,sum(used),sum(x>0 for x in d),sum(x>300 for x in d),
                   round((mean(g)-mean(d))/2,2),round(mean(g),2),max(d),round(mean(travel_delta),2)]
if __name__=='__main__':
    with (Path(__file__).parent/'results/queue_window.csv').open('w',newline='') as f:
        out=writer(f)
        for row in compare():
            out.writerow(row)
            print(*row)
