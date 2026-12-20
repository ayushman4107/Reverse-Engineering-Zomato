"""Explainable kitchen ordering, restricted to already eligible menus."""
from collections import Counter

def suggestions(menus,history):
    meals=Counter()
    visits={}
    for position,receipt in enumerate(history[:10]):
        if receipt['stage']!='delivered' or receipt['payment']!='paid':continue
        bill=receipt['bill']
        kitchen=bill['outlet']
        visits.setdefault(kitchen,position)
        meals.update({(kitchen,item['sku'],item['label']) for item in bill['rows']})
    result=[]
    for k in menus:
        matches=sorted((dict(sku=d['sku'],label=d['label'],count=n) for d in k['menu']
                        if (n:=meals[(k['id'],d['sku'],d['label'])])),
                       key=lambda r:(r['count'],r['label']),reverse=True)
        best=matches[0] if matches else dict(count=0,label='')
        result.append(dict(id=k['id'],count=best['count'],dish=best['label'],matches=matches,
                           age=visits.get(k['id'],10) if visits else None,
                           unseen=bool(visits) and k['id'] not in visits))
    # Python's stable sort preserves the distance order on tied scores.
    return dict(familiar=sorted(result,key=lambda r:-r['count']),
                explore=sorted(result,key=lambda r:not r['unseen']))

