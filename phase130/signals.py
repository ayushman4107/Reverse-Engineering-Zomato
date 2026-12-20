"""One vote per paid, delivered receipt. History is newest first."""
from collections import Counter

def profile(history):
    pos,neg=Counter(),Counter()
    seen=set()
    for age,r in enumerate(history[:10]):
        if r['stage']!='delivered' or r['payment']!='paid' or r['id'] in seen:
            continue
        seen.add(r['id'])
        k=r['bill']['outlet']
        stars=r.get('feedback',{}).get('stars')
        value={1:-2,2:-1,3:0,4:1.15,5:1.5}.get(stars,1)*.85**age
        if value>0:pos[k]+=value
        elif value<0:neg[k]-=value
    return pos,neg
