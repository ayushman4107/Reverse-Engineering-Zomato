"""Transparent restaurant ranker. Scores are ordering utilities, not probabilities."""
from collections import defaultdict
from math import sqrt,log1p
from backend.recommendations.signals import profile

TAGS={(1,'main'):'rice egg',(1,'side'):'salad cucumber',
      (2,'main'):'noodles pepper',(2,'side'):'dumplings corn',
      (5,'main'):'rice dal',(5,'side'):'rice lemon'}

def peers(c,user):
    # Bound the work even when the receipt archive grows. Only aggregates
    # produced by rank() leave this process.
    return c.execute("""WITH recent AS MATERIALIZED (
        SELECT oid,outlet FROM delivery_log ORDER BY finished DESC,oid DESC LIMIT 512)
        SELECT DISTINCT s.customer,r.outlet FROM recent r JOIN sales s ON s.id=r.oid
        LEFT JOIN meal_reviews f ON f.oid=r.oid
        WHERE s.customer<>? AND s.payment='paid' AND coalesce(f.stars,4)>=4""",(user,)).fetchall()

def tags(k):
    return set().union(*(set(d['tags']) if 'tags' in d else
        set(TAGS.get((k['id'],d['sku']),'').split()) for d in k['menu']))

def rank(menus,history,pairs,method='hybrid'):
    pos,neg=profile(history)
    buyers=defaultdict(set)
    for u,k in pairs:buyers[k].add(u)
    features={k['id']:tags(k) for k in menus}
    support={k:len(v) for k,v in buyers.items() if len(v)>=3}
    peak=max(support.values(),default=1)
    denom=sum(pos.values()) or 1
    result=[]
    for k,f in features.items():
        content=collab=0
        for j,w in pos.items():
            if j==k:continue
            g=features.get(j,set())
            if g and f:content+=w*len(g&f)/sqrt(len(f)*len(g))
            if j in support and k in support:
                n=len(buyers[j]&buyers[k])
                if n>=3:collab+=w*n/sqrt(support[j]*support[k])*n/(n+4)
        pop=log1p(support.get(k,0))/log1p(peak)
        repeat=pos[k]/(1+pos[k])
        parts={'Ordered before':.57*repeat,'Similar ingredients':.2*content/denom,
               'Often ordered together across visits':.32*collab/denom,
               'Popular with other diners':.10*pop}
        score={'nearest':0,'popular':pop,'repeat':repeat,'content':content/denom,
               'collaborative':collab/denom,'hybrid':sum(parts.values())-.8*neg[k]/(1+neg[k])}[method]
        why='Lower after your rating' if neg[k] else max(parts,key=parts.get) if any(parts.values()) else 'Nearby'
        result.append(dict(id=k,weight=round(score,7),why=why))
    return sorted(result,key=lambda r:-r['weight'])

def popular(menus,pairs):
    # Only return ordinal bands, never customer counts.
    groups=defaultdict(set)
    for uid,k in pairs:groups[k].add(uid)
    counts={m['id']:len(groups[m['id']]) for m in menus}
    levels=sorted({n for n in counts.values() if n>=3})
    bands={n:i+1 for i,n in enumerate(levels)}
    return [dict(id=k,weight=bands.get(n,0)) for k,n in counts.items()]
