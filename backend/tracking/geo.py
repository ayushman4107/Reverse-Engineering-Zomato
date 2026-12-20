"""Local metre grid for a fictional city. Only the latest fix lives in memory."""
from math import cos,radians,hypot,isfinite
from os import getenv
from threading import Lock
from time import time,monotonic

TTL=45
ORIGIN=(float(getenv('CITY_LAT','28.6139')),float(getenv('CITY_LON','77.2090')))
if not (-85<=ORIGIN[0]<=85 and -180<=ORIGIN[1]<=180):raise ValueError('Invalid demo origin')

def project(lat,lon):
    return (6371000*radians((lon-ORIGIN[1]+180)%360-180)*cos(radians(ORIGIN[0])),
            6371000*radians(lat-ORIGIN[0]))

class Positions:
    def __init__(self,clock=monotonic,wall=time):
        self.clock,self.wall=clock,wall
        self.lock=Lock()
        self.latest={}

    def put(self,rider,data,scope=None):
        if type(data)!=dict or set(data)!={'lat','lon','accuracy','at'}:raise ValueError()
        if any(type(v) not in (int,float) or abs(v)>1e14 or not isfinite(v) for v in data.values()):raise ValueError()
        lat,lon,accuracy,stamp=(data[k] for k in ('lat','lon','accuracy','at'))
        age=self.wall()-stamp/1000
        if not (-90<=lat<=90 and -180<=lon<=180 and 0<accuracy<=100 and -5<=age<30):raise ValueError()
        x,y=project(lat,lon)
        if hypot(x,y)>25000:raise ValueError('Outside the 25 km demo area.')
        with self.lock:
            now=self.clock()
            old=self.latest.get(rider)
            if old and old[0]>now and (stamp<=old[1] or now-old[2]<2):return False
            self.latest[rider]=(now+TTL-max(0,age),stamp,now,x,y,accuracy,scope)
            return True

    def clear(self,rider):
        with self.lock:self.latest.pop(rider,None)

    def snapshot(self):
        with self.lock:
            now=self.clock()
            self.latest={r:v for r,v in self.latest.items() if v[0]>now}
            return {r:(v[3],v[4],v[5],v[0]-now,v[6]) for r,v in self.latest.items()}

def choose(free,fixes,x,y):
    # The input is ordered by longest idle first. Preserve that order
    # for candidates within the uncertainty of the closest fix.
    distances=[(hypot(fixes[r][0]-x,fixes[r][1]-y),r) for r in free if r in fixes]
    if not distances:return free[0]
    best,rider=min(distances)
    return next(r for d,r in distances if d<=best+max(30,fixes[rider][2]))
