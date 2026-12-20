"""Keep the existing spatial eligibility rule and load menus in groups."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase30"))
from market import transaction,search

def grouped(db,x,y,t,*,limit=None,after=None,batch=100,trace=None):
    if type(batch)!=int or not 1<=batch<=200:raise ValueError("invalid batch")
    if limit is not None and (type(limit)!=int or limit<1):raise ValueError("invalid limit")
    with transaction(db,False) as c:
        if trace:c.set_trace_callback(trace)
        _,ids=search(c,x,y,t)
        if after is not None:
            if after not in ids:raise ValueError("results changed, restart search")
            ids=ids[ids.index(after)+1:]
        if limit is not None:ids=ids[:limit]
        return menus(c,ids,batch)

def menus(c,ids,batch=100):
    kitchens={}
    for i in range(0,len(ids),batch):
        keys=ids[i:i+batch]
        placeholders=",".join("?" for _ in keys)
        rows=c.execute(f"""SELECT o.name,d.outlet,d.sku,d.label,d.price,d.stock
                 FROM dishes d JOIN outlets o ON o.id=d.outlet
                 WHERE d.active=1 AND d.stock>0 AND d.outlet IN ({placeholders})
                 ORDER BY d.outlet,d.sku""",keys)
        for r in rows:
            vendor=r["outlet"]
            if vendor not in kitchens:
                kitchens[vendor]=dict(id=vendor,name=r["name"],menu=[])
            kitchens[vendor]["menu"].append({k:r[k] for k in ("outlet","sku","label","price","stock")})
    if len(kitchens)!=len(ids):
        raise RuntimeError("listing and available dishes disagree")
    return [kitchens[v] for v in ids]
