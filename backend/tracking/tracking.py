"""Limited location exchange for the shared app."""
from backend.orders.orders import transaction
import secrets
from backend.tracking.geo import ORIGIN
from backend.tracking.roads import route


def upload(h,body):
    view=h.room
    if view.role!='rider':return h.respond(403,dict(error='Rider only'))
    market=view.market
    with view.shift.lock:
        if type(body)!=dict:return h.respond(400,dict(error='Expected a location request.'))
        start=body=={'start':True}
        if not start:
            key=body.pop('session',None)
            if not key or view.shift.sharing!=(view.uid,key):
                return h.respond(409,dict(error='Location sharing ended.'))
            if body=={'stop':True}:
                view.shift.sharing=None
                market.positions.clear(view.identity)
                return h.respond(200,dict(shared=False))
        with transaction(market.db,False) as c:
            trip=c.execute('SELECT id,stage FROM orders WHERE rider=?',(view.identity,)).fetchone()
        if not view.shift.online and not trip:return h.respond(409,dict(error='Go online to share location.'))
        if start:
            key=secrets.token_urlsafe(18)
            market.positions.clear(view.identity)
            view.shift.sharing=(view.uid,key)
            return h.respond(200,dict(session=key))
        # A sample captured before the device learned of pickup remains private.
        claimed=body.pop('delivery',None)
        scope=trip[0] if trip and trip[1]=='en_route' and claimed==trip[0] else None
        try:accepted=market.positions.put(view.identity,body,scope)
        except ValueError as exc:
            return h.respond(400,dict(error=str(exc) or 'Waiting for a recent fix accurate to 100 m.'))
        return h.respond(200,dict(shared=accepted))

def track(h):
    view=h.room
    if view.role!='customer':return h.respond(403,dict(error='Customer only'))
    with transaction(view.market.db,False) as c:
        trip=c.execute("""SELECT t.id,t.rider,d.x,d.y FROM
                       (SELECT id FROM sales WHERE customer=? ORDER BY rowid DESC LIMIT 1) s
                       JOIN orders t ON t.id=s.id JOIN destinations d ON d.quote=t.id
                       WHERE t.stage='en_route'""",(view.customer.user,)).fetchone()
    if trip:
        oid,rider,x,y=trip
        fix=view.market.positions.snapshot().get(rider)
        if fix and fix[4]==oid and fix[3]>=1:
            east,north=round((fix[0]-x)/100)*100,round((fix[1]-y)/100)*100
            result=dict(order=oid,east=east,north=north,validSeconds=int(fix[3]))
            if ORIGIN==(28.6139,77.209) and abs(x+east)<=1550 and abs(y+north)<=1450:
                result['drop']=[x,y]
                result['route']=route(x+east,y+north,x,y)
            return h.respond(200,result)
    return h.respond(200,dict(order=None))
