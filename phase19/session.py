"""Trusted single-user demonstration of a fictional order. No payment network."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"phase14"))
from search import city,search,transaction,quote_for,checkout,line,Conflict
from provider import reconcile
from handoff import act,views
from customer import fetch

LABELS={
    "buy":"Place order","cancel":"Cancel order","confirm":"Confirm charge",
    "lose":"Lose payment reply","recover":"Check payment record","refund":"Confirm refund",
    "accept":"Accept order","refuse":"Decline order","ready":"Mark ready",
    "assign":"Assign A","swap":"Switch to B","arrive":"Report arrival",
    "pickup":"Collect meal","deliver":"Complete delivery"
}
OWNERS={
    "customer":["buy","cancel"],
    "kitchen":["accept","ready","refuse"],
    "rider":["assign","swap","arrive","pickup","deliver"],
    "payments":["confirm","lose","recover","refund"]
}

class Trip:
    def __init__(self,root):
        self.db,self.bank=city(root,count=0)
        with transaction(self.db,False) as c:
            if 1 not in search(c,100,100,43200)[1]:
                raise RuntimeError("Kitchen unavailable")
        self.oid,self.quote=quote_for(self.db,"local",1,100,100,43200,{line("regular"):1})
        self.started=False
        self.history=[]

    def state(self):
        if not self.started:
            return dict(order="quote",payment="not_started",rider=None,arrived=False,
                        delivery=0,version=0,net=0,stock=3,task=None,allowed=["buy"])
        v=views(self.db,self.oid)
        info=fetch(self.db,"local",self.oid)
        stage=info["order"]
        pay=info["payment"]
        who=v["courier"] or {}
        rider=who.get("rider")
        arrival=who.get("arrival_recorded",False)
        task=v["support"]["tasks"]["capture"]
        todo=[]
        if task=="waiting":
            todo.extend(["confirm","lose"])
        if task=="unknown":todo.append("recover")
        if pay=="refund_due":todo.append("refund")
        if stage=="placed":todo.extend(["accept","refuse"])
        if stage=="cooking":todo.append("ready")
        if stage in ("cooking","ready"):
            if not rider:todo.append("assign")
            elif rider=="A":todo.append("swap")
            if rider and not arrival:todo.append("arrive")
            if who.get("can_collect"):todo.append("pickup")
        if stage=="en_route":todo.append("deliver")
        if stage in ("awaiting_payment","placed","cooking","ready"):todo.append("cancel")
        with transaction(self.db,False) as c:
            stock=c.execute("SELECT stock FROM menu WHERE id='bowl'").fetchone()[0]
        return dict(order=stage,payment=pay,rider=rider,arrived=arrival,delivery=v["revision"],
                    version=info["version"],net=v["support"]["net"],stock=stock,task=task,allowed=todo)

    def step(self,action):
        before=self.state()
        if action not in before["allowed"]:
            raise Conflict("Action unavailable")
        if action=="buy":
            checkout(self.db,"local","meal",self.oid,43201)
            self.started=True
        elif action in ("confirm","refund","recover","lose"):
            class LostReply(Exception):pass
            def hook(point):
                if action=="lose" and point=="provider_saved":
                    raise LostReply()
            try:
                reconcile(self.db,self.bank,self.oid,"refund" if action=="refund" else "capture",hook)
            except LostReply:
                pass
        else:
            rider={"assign":"A","swap":"B"}.get(action,before["rider"] if action in ("arrive","pickup","deliver") else None)
            act(self.db,self.oid,str(len(self.history)),before["delivery"],
                "assign" if action=="swap" else action,rider)
        self.history.append(action)
        return self.state()

def replay(actions):
    with TemporaryDirectory() as tmp:
        trip=Trip(Path(tmp))
        state=trip.state()
        for action in actions:state=trip.step(action)
        return state
