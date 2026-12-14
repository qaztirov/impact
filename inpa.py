from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import BoundedSemaphore, Lock
from collections import OrderedDict
from time import monotonic
from urllib.parse import urlsplit
import os
ROOT=Path(__file__).resolve().parent
ALLOWED={p.name for p in ROOT.glob('*.html')}|{'app.js','theme.js','im.css','presentation.pdf','interview-logs.pdf','impact-light.pptx','impact-dark.pptx'}
CSP="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def setup(self):
        self.request.settimeout(8); super().setup()
    def end_headers(self):
        for k,v in {'Content-Security-Policy':CSP,'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), microphone=(), geolocation=()','Cache-Control':'no-cache'}.items(): self.send_header(k,v)
        super().end_headers()
    def allowed(self):
        path=urlsplit(self.path).path
        if path=='/': self.path='/index.html'; return True
        if path[1:] not in ALLOWED: self.send_error(404); return False
        return True
    def do_GET(self):
        if self.allowed(): super().do_GET()
    def do_HEAD(self):
        if self.allowed(): super().do_HEAD()
    def do_POST(self): self.send_error(405)
    def log_message(self,*args): pass
class Server(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=32
    slots=BoundedSemaphore(24)
    lock=Lock()
    clients=OrderedDict()
    def process_request(self,request,address):
        now=monotonic(); ip=address[0]
        with self.lock:
            start,count=self.clients.pop(ip,(now,0))
            if now-start>=60: start,count=now,0
            self.clients[ip]=(start,count+1)
            while len(self.clients)>2048: self.clients.popitem(last=False)
        if count>=120 or not self.slots.acquire(blocking=False):
            self.shutdown_request(request); return
        try: super().process_request(request,address)
        except BaseException: self.slots.release(); raise
    def process_request_thread(self,*args):
        try: super().process_request_thread(*args)
        finally: self.slots.release()
if __name__=='__main__':
    port=int(os.environ.get('PORT',8000))
    print(f'IMPACT: http://localhost:{port}',flush=True)
    Server(('127.0.0.1',port),Handler).serve_forever()
