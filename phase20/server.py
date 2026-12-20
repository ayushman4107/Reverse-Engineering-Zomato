"""Local-only order teaching service. One temporary trip shared by trusted local tabs."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock,Thread
from uuid import uuid4
import argparse
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[0]/"phase19"))
from session import Trip,OWNERS,LABELS,Conflict

class Invalid(ValueError):
    pass

class Room:
    def __init__(self,root,inventory=None):
        self.root=root
        self.lock=Lock()
        self.receipts={}
        self.trip=Trip(root)
        self.inventory=inventory
        if inventory:
            inventory.install(self.trip.db)
        self.id=uuid4().hex

    def _snapshot(self):
        snapshot=dict(room=self.id,revision=len(self.trip.history),state=self.trip.state(),
                      history=list(self.trip.history))
        if self.inventory:
            snapshot["inventory"]=self.inventory.totals(self.trip.db)
        return snapshot

    def snapshot(self):
        with self.lock:
            return self._snapshot()

    def lookup(self,cmd):
        if type(cmd)!=dict or set(cmd)!={"request","room"} or not all(
                type(x)==str and 0<len(x)<=64 for x in cmd.values()):
            raise Invalid("A room and request number are required")
        with self.lock:
            if cmd["room"]!=self.id:
                raise Conflict("A different exercise is open")
            found=self.receipts.get(cmd["request"])
            return dict(accepted=found[1] if found else None,decision=found[0].copy() if found else None,
                        current=self._snapshot())

    def apply(self,cmd):
        if type(cmd)!=dict or set(cmd)!={"room","revision","role","action","request"}:
            raise Invalid("Expected a complete decision")
        room,rev,role,action,key=(cmd[k] for k in ("room","revision","role","action","request"))
        if not all(type(s)==str and 0<len(s)<=64 for s in (room,role,action,key)) or type(rev)!=int or rev<0:
            raise Invalid("Invalid decision values")
        if role not in OWNERS or action not in OWNERS[role]:
            raise Invalid("Choose an action for the selected role")
        with self.lock:
            if room!=self.id:raise Conflict("A different exercise is open")
            if key in self.receipts:
                prior,accepted=self.receipts[key]
                if prior!=cmd:raise Conflict("Request already used for another decision")
                return dict(accepted=accepted,repeated=True,current=self._snapshot())
            if rev!=len(self.trip.history):
                raise Conflict("Order changed. Review the current state before deciding.")
            self.trip.step(action)
            number=len(self.trip.history)
            self.receipts[key]=(cmd.copy(),number)
            return dict(accepted=number,repeated=False,current=self._snapshot())

class Handler(BaseHTTPRequestHandler):
    @property
    def room(self):
        return self.server.room

    timeout=8
    def log_message(self,*args):
        pass

    def respond(self,status,obj,mime="application/json"):
        body=json.dumps(obj).encode() if mime=="application/json" else obj
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        host=self.headers.get("Host")
        if len(self.headers.get_all("Host",[]))!=1 or host not in getattr(self.server,"hosts",(self.server.authority,)):
            self.respond(403,{"error":"Use the printed loopback address"})
            return False
        return True

    def correct_origin(self):
        scheme=getattr(self.server,'scheme','http')
        return self.headers.get_all('Origin',[])==[scheme+'://'+self.headers.get('Host','')]

    def do_GET(self):
        if not self.valid_host():return
        if self.path=="/state":
            self.respond(200,self.room.snapshot())
        elif self.path=="/options":
            self.respond(200,dict(roles=OWNERS,labels=LABELS))
        elif self.path in self.server.assets:
            data,mime=self.server.assets[self.path]
            self.respond(200,data,mime)
        else:self.respond(404,{"error":"Unknown page"})

    def do_POST(self):
        if not self.valid_host():return
        if self.path not in ("/decision","/receipt"):return self.respond(404,{"error":"Unknown operation"})
        if not self.correct_origin():
            return self.respond(403,{"error":"Use this exercise's local window"})
        if self.headers.get_content_type()!="application/json":
            return self.respond(415,{"error":"Expected JSON"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 1<=size<=2048:raise Invalid("Invalid decision length")
            cmd=json.loads(self.rfile.read(size))
        except (ValueError,RecursionError):
            return self.respond(400,{"error":"Invalid decision body"})
        try:
            reply=self.room.lookup(cmd) if self.path=="/receipt" else self.room.apply(cmd)
        except Invalid as e:
            return self.respond(400,{"error":str(e)})
        except Conflict as e:
            return self.respond(409,{"error":str(e),"current":self.room.snapshot()})
        self.respond(200,reply)

@contextmanager
def serve(port=0,assets=None,inventory=None):
    with TemporaryDirectory() as folder:
        with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
            server.daemon_threads=False
            server.room=Room(Path(folder),inventory)
            server.assets=assets or {}
            server.authority="127.0.0.1:"+str(server.server_port)
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                yield "http://"+server.authority
            finally:
                server.shutdown()
                thread.join()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=0)
    args=parser.parse_args()
    with serve(args.port) as url:
        print("Local order state",url+"/state",flush=True)
        print("Stop with Ctrl+C. The temporary exercise will close.")
        try:
            from threading import Event
            Event().wait()
        except KeyboardInterrupt:
            pass
