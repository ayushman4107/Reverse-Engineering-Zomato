"""Min-cost matching for the oldest accepted tickets and eligible partners."""
from math import hypot
from backend.tracking.roads import route
from backend.tracking.geo import ORIGIN

def solve(cost):
    """Rectangular Hungarian algorithm. Rows <= columns, O(rows^2 * columns)."""
    if not cost:return []
    n,m=len(cost),len(cost[0])
    if n>m or any(len(row)!=m for row in cost):raise ValueError('Need one candidate per ticket')
    u,v=[0]*(n+1),[0]*(m+1)
    owner,parent=[0]*(m+1),[0]*(m+1)
    for i in range(1,n+1):
        owner[0]=i
        j=0
        best=[float('inf')]*(m+1)
        used=set()
        while owner[j]:
            used.add(j)
            a=owner[j]
            delta=float('inf')
            for b in range(1,m+1):
                if b in used:continue
                slack=cost[a-1][b-1]-u[a]-v[b]
                if slack<best[b]:best[b],parent[b]=slack,j
                if best[b]<delta:delta,k=best[b],b
            for b in range(m+1):
                if b in used:
                    u[owner[b]]+=delta
                    v[b]-=delta
                else:best[b]-=delta
            j=k
        while j:
            k=parent[j]
            owner[j]=owner[k]
            j=k
    result=[None]*n
    for j,a in enumerate(owner[1:]):
        if a:result[a-1]=j
    return result

def travel(x,y,dx,dy):
    distance=hypot(dx-x,dy-y)
    path=route(x,y,dx,dy) if ORIGIN==(28.6139,77.209) else None
    if path and path['minutes']:return sum(path['minutes'])*30,'road'
    if distance<150:return round(distance/2),'near'
    return round(90+distance/3),'approximate'

def dispatch_slack(seconds,samples,manual):
    # A new kitchen has no calibrated clock. Reserve half its quoted slack.
    return seconds if manual or samples>=3 else seconds/2

def penalty(seconds,prep):
    # A second of food delay costs more than a second of paid rider waiting.
    return 3*max(0,seconds-prep)+.35*max(0,prep-seconds)+.55*seconds

def assign(free,fixes,jobs):
    # No telemetry means no evidence to break idle order.
    if not jobs or not any(r in fixes for r in free):return free[:len(jobs)]
    trips={}
    costs=[]
    for x,y,prep in jobs:
        row=[]
        for i,r in enumerate(free):
            key=r,x,y
            if r in fixes:
                a,b,error=fixes[r][:3]
                if key not in trips:trips[key]=travel(a,b,x,y)[0]
                t=trips[key]+error/4
            else:
                # Unlocated riders can cover overflow. Assign them to jobs
                # with more slack when there is a choice.
                t=900
            row.append(round(penalty(t,prep))+min(i,8)*6+(0 if r in fixes else 100000))
        costs.append(row)
    return [free[i] for i in solve(costs)]
