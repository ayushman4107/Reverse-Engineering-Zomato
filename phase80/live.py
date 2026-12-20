"""Bounded, authenticated change notifications. The database is authoritative."""
from threading import Lock,Event,BoundedSemaphore
from collections import defaultdict
from time import monotonic

class Signals:
    def __init__(self):
        self.lock=Lock()
        self.values={}
        self.waiters=defaultdict(set)
        self.limits={'customer':64,'restaurant':24,'rider':24}
        self.slots={role:BoundedSemaphore(n) for role,n in self.limits.items()}

    def __setitem__(self,key,value):
        with self.lock:
            self.values[key]=value
            for event in self.waiters.get(key,()):event.set()

    def get(self,key,default):
        with self.lock:
            token=self.values.get(key,default)
            if key[0]=='customer':token+=':'+self.values.get(('menu',None),'0')
            return token

    def stream(self,h):
        room=h.room
        slot=self.slots[room.role]
        if not slot.acquire(False):return h.respond(503,{'error':'Use periodic updates.'})
        event=Event()
        event.set()
        keys=[room.signal_key]
        if room.role=='customer':keys.append(('menu',None))
        try:
            with self.lock:
                for key in keys:self.waiters[key].add(event)
            h.close_connection=True
            h.send_response(200)
            h.send_header('Content-Type','text/event-stream')
            h.send_header('Cache-Control','no-store')
            h.send_header('Connection','close')
            h.end_headers()
            until=monotonic()+240
            while monotonic()<until and not h.server.closing.is_set():
                changed=event.wait(4)
                if changed:event.clear()
                if h.server.directory.resolve(room.role,h.headers.get('Authorization')) is not room:return
                h.wfile.write(b'data: refresh\n\n' if changed else b': pulse\n\n')
                h.wfile.flush()
        except OSError:pass
        finally:
            with self.lock:
                for key in keys:
                    self.waiters[key].discard(event)
                    if not self.waiters[key]:del self.waiters[key]
            slot.release()
