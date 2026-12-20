"""Local teaching lab. Own shop, private volumes, aggregate telemetry only."""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Thread,Event
import sys,subprocess,json,os,re,time,math

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'phase75'))
from cluster import configure

QUERY="""SELECT json_build_object(
 'sessions',(SELECT count(DISTINCT uid) FROM buyer_sessions WHERE expires>now()),
 'kitchens',(SELECT count(DISTINCT d.outlet) FROM orders o JOIN destinations d ON o.id=d.quote WHERE stage IN ('placed','cooking','ready')),
 'available',(SELECT count(*) FROM shifts s WHERE online AND NOT silent AND last_seen>now()-interval '90 seconds' AND NOT EXISTS(SELECT FROM orders o WHERE o.rider=s.rider)),
 'queue',(SELECT count(*) FROM refresh_queue)+(SELECT count(*) FROM prep_jobs),
 'queries',(SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND state='active' AND pid<>pg_backend_pid()),
 'tickets',(SELECT count(*) FROM orders WHERE stage IN ('placed','cooking','ready','en_route')),
 'sales',(SELECT count(*) FROM ledger WHERE kind='capture'),
 'delivered',(SELECT count(*) FROM orders WHERE stage='delivered'))"""

def collect(control):
    with ThreadPoolExecutor(3) as pool:
        db=pool.submit(control,'exec','-T','db','psql','-XAt','-U','postgres','-d','tiffin','-c',QUERY)
        cache=pool.submit(control,'exec','-T','cache','redis-cli','info','stats')
        logs=pool.submit(control,'logs','--no-log-prefix','--since','60s','--tail','2000','gateway')
        data=json.loads(db.result())
        data['hits']=None
        try:
            stats=dict(re.findall(r'keyspace_(hits|misses):(\d+)',cache.result()))
            h,m=int(stats['hits']),int(stats['misses'])
            if h+m:data['hits']=str(round(100*h/(h+m)))+'%'
        except (KeyError,subprocess.SubprocessError):pass
        rows=re.findall(r'metric (\d+) ([\d.]+) [^\n]*?(\d+\.\d+\.\d+\.\d+):8711\s*$',logs.result(),re.M)
        times=sorted(float(row[1])*1000 for row in rows)
        counts=sorted([sum(x[2]==ip for x in rows) for ip in set(x[2] for x in rows)],reverse=True)
        data.update(requests=len(rows),errors=sum(int(x[0])>=500 for x in rows),
                    p95=round(times[math.ceil(.95*len(times))-1]) if rows else None,
                    counts=(counts+[0,0])[:2],stamp=int(time.time()))
        return data

class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port):return self.send_error(403)
        if self.path=='/':body=Path(__file__).with_name('dashboard.html').read_bytes()
        elif self.path=='/metrics':body=json.dumps(self.server.latest).encode()
        else:return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type','application/json' if self.path=='/metrics' else 'text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args):pass

def main():
    os.environ.update(EXTERNAL_BASE='2871',SHOP_MODE='local',SHOP_HOST='127.0.0.1')
    compose=configure('tiffin-portfolio')+['-f',str(ROOT/'phase101/lab.yaml')]
    def control(*args):
        return subprocess.check_output(compose+list(args),text=True,stderr=subprocess.DEVNULL,timeout=10)
    if '--codes' in sys.argv:
        print(control('exec','-T','api','cat','/operator/invitations'))
        return
    stop=Event()
    with HTTPServer(('127.0.0.1',28710),Page) as server:
        server.latest={}
        def poll():
            while not stop.is_set():
                try:server.latest=collect(control)
                except (ValueError,subprocess.SubprocessError):server.latest={}
                stop.wait(5)
        try:
            subprocess.run(compose+['up','-d','--wait','--wait-timeout','120'],check=True)
            print('Open http://127.0.0.1:28710/   Ctrl+C stops this lab and preserves its data.',flush=True)
            Thread(target=poll,daemon=True).start()
            server.serve_forever()
        except KeyboardInterrupt:pass
        finally:
            stop.set()
            subprocess.run(compose+['down'],check=True)
if __name__=='__main__':main()
