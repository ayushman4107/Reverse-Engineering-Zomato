"""Paired out-of-sample test of a conservative policy for uncertain prep."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'phase136'))
from stress import grid,assign
import allocation
from functools import lru_cache

# Only this synthetic harness revisits hundreds of fictional destinations.
# Never retain real rider fixes.
def cautious(riders,fixes,jobs):
    return assign(riders,fixes,[(x,y,allocation.dispatch_slack(p,0,False)) for x,y,p in jobs])

if __name__=='__main__':
    allocation.travel=lru_cache(maxsize=16000)(allocation.travel)
    result={}
    for name,policy in [('original',assign),('half_prep',cautious)]:
        result[name]=grid(1375,policy,800)
        print(name,result[name])
    (HERE/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
