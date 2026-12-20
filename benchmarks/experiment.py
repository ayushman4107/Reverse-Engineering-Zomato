"""Reproducible synthetic evaluation. No account, order or GPS files."""
from pathlib import Path
import sys,json
from random import Random
from statistics import mean
from math import hypot
from collections import defaultdict
HERE=Path(__file__).resolve().parent
from backend.recommendations.ranking import rank
from backend.dispatch.allocation import assign,travel
from backend.tracking.geo import choose
from backend.tracking.arrival_window import forecast

def interval(values):
    rng=Random(450)
    samples=sorted(mean(rng.choices(values,k=len(values))) for _ in range(1000))
    return [round(i,4) for i in [mean(values),samples[24],samples[974]]]

def average(rows):
    return {k:round(mean(r[k] for r in rows),4) for k in rows[0]}

def feed(seed,worlds):
    rng=Random(seed)
    methods='nearest popular repeat content collaborative hybrid'.split()
    data=defaultdict(list)
    differences=[]
    segments=['cold','regular','variety','switch','random']
    for world in range(worlds):
        # A global cutoff. All histories exist before any target is drawn.
        menus=[dict(id=i,menu=[dict(sku='dish',tags=[i//4])]) for i in range(24)]
        def pick(group):
            if rng.random()<.13:return rng.choice([0,4,8])
            if rng.random()<.18:return rng.randrange(24)
            return rng.choice(group)
        customers=[]
        pairs=set()
        for u in range(60):
            seg=segments[u%5]
            cuisine=rng.randrange(6)
            favorite=4*cuisine+rng.randrange(4)
            # Latent preference crosses ingredient families.
            group=[favorite,favorite,(favorite+8)%24,4*cuisine+(favorite+1)%4]
            if seg=='variety':group=list(range(4*cuisine,4*cuisine+4))
            past=[pick(group) for _ in range(0 if seg=='cold' else 8)]
            pairs.update((u,k) for k in past)
            history=[dict(id=i,bill=dict(outlet=k),payment='paid',stage='delivered') for i,k in enumerate(reversed(past))]
            customers.append((u,seg,group,history))
        delta=[]
        for u,seg,group,h in customers:
            rng.shuffle(menus)
            others=sorted(p for p in pairs if p[0]!=u)
            predictions={m:[e['id'] for e in rank(menus,h,others,m)] for m in methods}
            target=rng.randrange(24) if seg=='random' else pick([(k+5)%24 for k in group] if seg=='switch' else group)
            hits={}
            for m,ids in predictions.items():
                place=ids.index(target)+1
                hits[m]=int(place<=3)
                row=dict(top1=int(place==1),precision3=hits[m]/3,recall3=hits[m],mrr=1/place,
                         cuisines3=len({k//4 for k in ids[:3]}))
                data['all',m].append(row)
                data[seg,m].append(row)
            delta.append(hits['hybrid']-hits['repeat'])
        differences.append(mean(delta))
    return dict(n=worlds*60,hybrid_minus_repeat_recall3=interval(differences),
                metrics={s:{m:average(data[s,m]) for m in methods} for s in ['all']+segments})

def delivery(seed,batches):
    rng=Random(seed)
    kitchens=[(0,0),(850,450),(-700,550),(-850,-650),(400,-800)]
    locations=[(x,y) for x in range(-1200,1201,300) for y in range(-1200,1201,300)]
    matrix={(p,k):travel(*p,*k) for p in locations for k in kitchens}
    points=defaultdict(list)
    delta=defaultdict(list)
    for batch in range(batches):
        # Same travel outcomes and kitchen delays for every policy.
        k=2 if batch%2 else 6
        riders=list(range(k))
        actual=rng.sample(locations,k)
        fixes={r:(*actual[r],15) for r in riders if rng.random()>.15}
        jobs=[(*rng.choice(kitchens),rng.choice([0,0,120,300,600,900])) for i in riders]
        prep=[max(0,p+rng.gauss(0,100)) if p else 0 for x,y,p in jobs]
        onward=[rng.uniform(100,650) for i in riders]
        observed=[t*rng.uniform(.75,1.45) for t in onward]
        trips=[]
        for x,y,p in jobs:
            row=[]
            for loc in actual:
                base=matrix[loc,(x,y)][0]
                # Simulator uses a mixture of road and straight-line time.
                row.append((.7*base+.3*hypot(x-loc[0],y-loc[1])/3)*rng.uniform(.65,1.55))
            trips.append(row)
        def greedy():
            free=riders.copy()
            selected=[]
            for x,y,p in jobs:
                r=choose(free,fixes,x,y)
                selected.append(r)
                free.remove(r)
            return selected
        strategies={'nearest':greedy(),'batch':assign(riders,fixes,jobs)}
        duration={}
        for method,selected in strategies.items():
            assert sorted(selected)==riders
            rows=[]
            for i,r in enumerate(selected):
                x,y,p=jobs[i]
                t=trips[i][r]
                seconds=max(t,prep[i])+90+observed[i]
                rows.append(dict(food_wait=max(0,t-prep[i]),rider_wait=max(0,prep[i]-t),
                                 duration=seconds,travel=t,delay_over_5m=int(t-prep[i]>300)))
                if r in fixes and method=='batch':
                    a=matrix[actual[r],(x,y)][0]
                    center,low,high=forecast(p,a,onward[i])
                    points['eta'].append(dict(mae=abs(seconds-center),serial_mae=abs(seconds-(p+a+90+onward[i])),
                        coverage=int(low*60<=seconds<=high*60),width=(high-low)*60))
            duration[method]=mean(row['duration'] for row in rows)
            points[method+str(k)].extend(rows)
            points[method].extend(rows)
        delta[k].append(duration['batch']-duration['nearest'])
    return dict(batches=batches,eta_n=len(points['eta']),orders=len(points['batch']),
        batch_minus_nearest_seconds={k:interval(values) for k,values in delta.items()},metrics={m:average(v) for m,v in points.items()})

if __name__=='__main__':
    result=dict(feed=feed(1397,48),delivery=delivery(1398,600))
    (HERE/'results/results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print('Hybrid minus repeat',result['feed']['hybrid_minus_repeat_recall3'])
    print('Batch minus nearest',result['delivery']['batch_minus_nearest_seconds'])
