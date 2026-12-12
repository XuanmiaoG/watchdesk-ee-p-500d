"""Per-trial model gateway. The benchmark child receives a disposable local token."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import secrets
from threading import Thread
import urllib.request
import urllib.error


@contextmanager
def gateway(key, model):
    token=secrets.token_urlsafe(36)
    class Proxy(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_POST(self):
            if not secrets.compare_digest(self.headers.get("Authorization",""),"Bearer "+token):
                return self.send_error(403)
            if self.path not in ("/v1/responses","/v1/chat/completions"):
                return self.send_error(404)
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=4_000_000:return self.send_error(413)
            try:
                payload=json.loads(self.rfile.read(size))
                if payload.get("model")!=model or payload.get("stream"):return self.send_error(400)
                req=urllib.request.Request("https://api.openai.com"+self.path,
                    data=json.dumps(payload).encode(),headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=150) as res: body=res.read()
                self.send_response(200);self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
            except urllib.error.HTTPError as e:self.send_error(e.code)
            except (ValueError,OSError):self.send_error(502)
    server=ThreadingHTTPServer(("127.0.0.1",0),Proxy)
    Thread(target=server.serve_forever,daemon=True).start()
    try:yield f"http://127.0.0.1:{server.server_port}/v1",token
    finally:server.shutdown();server.server_close()
