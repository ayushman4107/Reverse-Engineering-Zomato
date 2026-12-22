"""Local directed graph. No customer identifiers or live GPS in the route cache."""
from pathlib import Path
from math import hypot,ceil
from heapq import heappop,heappush
from collections import defaultdict
from functools import lru_cache
import json

data=json.loads((Path(__file__).resolve().parents[2]/'apps/customer/map/delhi.json').read_text(encoding='utf8'))
points=data['points']
arcs=defaultdict(list)
grid=defaultdict(list)
def length(a,b):return hypot(a[0]-b[0],a[1]-b[1])
def cell(x):return int(x//260)

for kind,one,name,speed,nodes in data['ways']:
    if kind<=0:continue
    for a,b in zip(nodes,nodes[1:]):
        u,v=points[a],points[b]
        metres=length(u,v)
        seconds=metres*3.6/speed
        arcs[a].append((b,seconds))
        if not one:arcs[b].append((a,seconds))
        if not metres:continue
        for i in range(cell(min(u[0],v[0])),cell(max(u[0],v[0]))+1):
            for j in range(cell(min(u[1],v[1])),cell(max(u[1],v[1]))+1):
                grid[i,j].append((a,b,one,seconds))
# Only snap to streets connected both ways to the main network.
def reachable(graph,seed):
    seen=set()
    stack=[seed]
    while stack:
        n=stack.pop()
        if n not in seen:
            seen.add(n)
            stack.extend(v for v,_ in graph.get(n,()))
    return seen
reverse=defaultdict(list)
for a,edges in arcs.items():
    for b,seconds in edges:reverse[b].append((a,seconds))
seed=max(arcs,key=lambda i:len(arcs[i])+len(reverse[i]))
network=reachable(arcs,seed)&reachable(reverse,seed)
if len(network)<len(arcs)//2:raise ValueError('Check the road extract connectivity')
del data

def snaps(x,y):
    found=[]
    nearby={s for i in range(cell(x)-1,cell(x)+2) for j in range(cell(y)-1,cell(y)+2) for s in grid[i,j]}
    for a,b,one,seconds in nearby:
        if a not in network or b not in network:continue
        u,v=points[a],points[b]
        dx,dy=v[0]-u[0],v[1]-u[1]
        t=min(1,max(0,((x-u[0])*dx+(y-u[1])*dy)/(dx*dx+dy*dy)))
        p=(round(u[0]+t*dx),round(u[1]+t*dy))
        d=length(p,(x,y))
        if d<=260:found.append((d,a,b,t,p,seconds,one))
    options=[]
    for d,a,b,t,p,seconds,one in sorted(found)[:6]:
        if d>min(found)[0]+45:break
        options.append((a,b,t,p,seconds,d))
        if not one:options.append((b,a,1-t,p,seconds,d))
    return tuple(options)

@lru_cache(maxsize=8)
def tree(dx,dy):
    # Reverse Dijkstra once per public destination. No rider locations in the cache.
    end=snaps(dx,dy)
    dist,nxt,final,queue={},{},{},[]
    for a,b,t,q,sec,gap in end:
        cost=gap+t*sec
        if cost<dist.get(a,float('inf')):
            dist[a]=cost;final[a]=q;heappush(queue,(cost,a))
    while queue:
        cost,node=heappop(queue)
        if cost!=dist[node]:continue
        for n,seconds in reverse[node]:
            if cost+seconds<dist.get(n,float('inf')):
                dist[n]=cost+seconds;nxt[n]=node
                heappush(queue,(dist[n],n))
    return end,dist,nxt,final

def route(x,y,dx,dy,*,preview=False):
    if abs(x)>1550 or abs(y)>1450 or abs(dx)>1550 or abs(dy)>1450:return None
    if not preview and hypot(dx-x,dy-y)<150:return dict(path=[],metres=0,minutes=None,summary="Near drop-off")
    end,dist,nxt,final=tree(dx,dy)
    best=float('inf')
    path=None
    for a,b,t,p,sec,gap in snaps(x,y):
        cost=gap+(1-t)*sec+dist.get(b,float('inf'))
        if cost<best:
            best=cost;path=[p,points[b]]
            n=b
            while n in nxt:
                n=nxt[n];path.append(points[n])
            path.append(final[n])
        for c,d,f,q,_,tail in end:
            if (a,b)==(c,d) and f>=t and gap+tail+(f-t)*sec<best:
                best=gap+tail+(f-t)*sec;path=[p,q]
    if not path:return None
    metres=round(sum(length(a,b) for a,b in zip(path,path[1:])))
    access=round(length(path[0],(x,y))+length(path[-1],(dx,dy)))
    low=max(1,ceil((best+45)/60))
    high=max(low+1,ceil((best*1.45+105)/60))
    return dict(path=path,access=access,metres=metres,minutes=[low,high],
                summary=f'{low}–{high} min estimated · {metres/1000:.1f} km by road + {access} m access')
