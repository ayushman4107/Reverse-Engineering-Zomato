"""External validity checks. Outcomes below never call the map or ranker."""
from pathlib import Path
import sys,json
from random import Random
from statistics import mean
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'phase134'))
from experiment import choose,assign,rank,interval

def small_shop():
    menus=[dict(id=i,menu=[dict(sku='main'),dict(sku='side')]) for i in (1,2,5)]
    ids=[1,2,5]
    rng=Random(1360)
    result={}
    for segment in ('new','loyal','change','uniform'):
        scores={m:[] for m in ('nearest','repeat','popular','hybrid')}
        for _ in range(1000):
            prior=rng.choices(ids,[5,3,2])[0]
            sample=lambda:prior if rng.random()<.58 else rng.choice(ids)
            h=[dict(id=i,stage='delivered',payment='paid',bill=dict(outlet=sample()))
               for i in range(0 if segment=='new' else 5)]
            buyers=[(u,rng.choices(ids,[5,3,2])[0]) for u in range(40)]
            target={'new':sample(),'loyal':sample(),'change':rng.choice([k for k in ids if k!=prior]),
                    'uniform':rng.choice(ids)}[segment]
            rng.shuffle(menus)
            for method in scores:
                scores[method].append(int(rank(menus,h,buyers,method)[0]['id']==target))
        result[segment]={m:mean(v) for m,v in scores.items()}
    return result

def grid(seed=1361,policy=assign,tests=500):
    # Independent city: rectilinear travel, occasional congestion. Map points
    # are deliberately mismatched, as a stress test for geographic transfer.
    rng=Random(seed)
    result={}
    for mode in ('fresh','one_missing','none','wrong_prep'):
        diff=[]
        changes=0
        for _ in range(tests):
            def point():return (rng.randrange(-10,11)*100,rng.randrange(-10,11)*100)
            positions=[point(),point()]
            fixes={i:(*xy,20) for i,xy in enumerate(positions[:{'none':0,'one_missing':1}.get(mode,2)])}
            jobs=[(*point(),rng.choice([0,120,600,900])) for i in range(2)]
            truth=[]
            for x,y,p in jobs:
                prep=900-p if mode=='wrong_prep' else p
                truth.append([max(prep,(abs(x-a)+abs(y-b))/rng.uniform(2,5)+rng.uniform(0,60)) for a,b in positions])
            first=choose([0,1],fixes,*jobs[0][:2])
            baseline=[first,1-first]
            selected=policy([0,1],fixes,jobs)
            changes+=int(baseline!=selected)
            diff.append(mean(truth[i][selected[i]]-truth[i][baseline[i]] for i in range(2)))
        result[mode]=dict(changed=changes,seconds=interval(diff))
    assert result['none']['changed']==0
    return result

if __name__=='__main__':
    data=dict(three_kitchen_top1=small_shop(),independent_grid=grid())
    (HERE/'stress.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')
    print(data)
