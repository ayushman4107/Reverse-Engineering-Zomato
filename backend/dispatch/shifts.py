"""A rider's availability controls new offers. An assigned trip survives a restart."""
from threading import RLock
import secrets
from backend.api.app import transaction,Invalid,Conflict

class Shift:
    def __init__(self,market,rider):
        self.market=market
        self.rider=rider
        self.lock=RLock()
        self.online=False
        self.sharing=None
        with transaction(market.db,False) as c:
            self.resuming=bool(c.execute('SELECT 1 FROM orders WHERE rider=?',(rider,)).fetchone())
        self.version=secrets.token_hex(8)

    def set_online(self,cmd):
        if set(cmd)!={'kind','online','version'} or type(cmd['online'])!=bool or type(cmd['version'])!=str:
            raise Invalid('Choose online or offline.')
        with self.lock:
            if cmd['version']!=self.version:raise Conflict('Shift changed. Check your current availability.')
            if getattr(self.market.db,'postgres',False):
                from backend.dispatch.dispatch import availability
                with transaction(self.market.db) as c:availability(c,self.rider,cmd['online'])
            elif not cmd['online']:
                with transaction(self.market.db,False) as c:
                    if c.execute('SELECT 1 FROM orders WHERE rider=?',(self.rider,)).fetchone():
                        raise Conflict('Complete your active delivery before going offline.')
            if not cmd['online'] and hasattr(self.market,'positions'):
                self.sharing=None
                self.market.positions.clear(self.rider)
            self.online=cmd['online']
            self.version=secrets.token_hex(8)
            if getattr(self.market.db,'postgres',False):self.market.signals['rider',self.rider]=self.version

    def signal(self):
        with self.lock:
            # The pool can change while a rider is offline. Only an active trip needs those updates.
            if not self.online and not self.resuming:return self.version
            return self.version+':'+self.market.signals.get(('rider',self.rider if getattr(self.market.db,'postgres',False) else None),'0')

