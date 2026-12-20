"""Pre-pickup delivery estimate. Never expose the rider fix or route to pickup."""
from backend.dispatch.allocation import travel
from math import ceil

def forecast(prep,approach,delivery,uncertain=False):
    # Concurrent activities, then handoff and onward delivery.
    center=max(prep,approach)+90+delivery
    margin=(180 if uncertain else 75)+.2*max(prep,approach)+.25*delivery
    return center,max(1,int((center-margin)//60)),ceil((center+margin)/60)

def estimate(row,positions):
    if row['stage'] not in ('cooking','ready') or not row['rider'] or row['silent']:return None
    x,y=row['kx'],row['ky']
    approach=0
    source='arrived'
    if not row['arrived']:
        fix=positions.snapshot().get(row['rider'])
        if not fix:return None
        approach,source=travel(*fix[:2],x,y)
    leg,mode=travel(x,y,row['dx'],row['dy'])
    prep=row['prep']
    if row['stage']=='cooking' and not prep:return None
    remaining=row['remaining'] if prep else 0
    rough='approximate' in (mode,source) or bool(prep and (prep['samples']<3 or not remaining))
    _,low,high=forecast(remaining,approach,leg,rough)
    return dict(low=low,high=high,rough=rough,asOf=int(row['checked']))
