"""Loopback-only model relay; reach it remotely through an SSH reverse tunnel."""
import argparse,json,secrets,threading,time,uuid,subprocess,sys,os,signal
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .model import Model

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=18761);p.add_argument('--token-file',type=Path,required=True);p.add_argument('--model',default='gpt-5.6-luna');a=p.parse_args()
    a.token_file.parent.mkdir(parents=True,exist_ok=True)
    if not a.token_file.exists():a.token_file.write_text(secrets.token_urlsafe(32));a.token_file.chmod(0o600)
    token=a.token_file.read_text().strip();lock=threading.Semaphore(4)
    def decide(history,tools,instructions=None):
        payload={'model':a.model,'history':history,'tools':tools,'instructions':instructions}
        proc=subprocess.Popen([sys.executable,'-m','oncall.model_worker'],cwd=Path(__file__).resolve().parents[1],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,start_new_session=True)
        try:stdout,stderr=proc.communicate(json.dumps(payload),timeout=150)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid,signal.SIGKILL);proc.communicate()
            raise TimeoutError('Isolated SDK request exceeded 150 seconds')
        if proc.returncode:raise RuntimeError('Isolated SDK request failed: '+stderr[-1500:])
        result=json.loads(stdout);return result['decision'],result['usage']
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_POST(self):
            if self.path not in {'/decision','/v1/chat/completions'} or not secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+token):self.send_error(403);return
            size=int(self.headers.get('Content-Length','0'))
            if size<1 or size>2000000:self.send_error(413);return
            try:
                req=json.loads(self.rfile.read(size))
                if self.path=='/decision':
                    with lock:decision,usage=decide(req['history'],req['tools'])
                    result={'decision':decision,'usage':usage,'model':a.model}
                else:
                    if req.get('stream'):raise ValueError('Judge streaming is unsupported')
                    instruction='You are an evaluation judge. Follow the supplied grading rubric exactly. Return action final, arguments {}, and put the complete requested judge response (including JSON if requested) in answer. Do not call tools.'
                    with lock:decision,usage=decide(req['messages'],{},instruction)
                    if decision['action']!='final':raise ValueError('Judge attempted a tool call')
                    result={'id':'chatcmpl-'+uuid.uuid4().hex,'object':'chat.completion','created':int(time.time()),'model':a.model,'choices':[{'index':0,'message':{'role':'assistant','content':decision['answer']},'finish_reason':'stop'}],'usage':{'prompt_tokens':usage.get('inputTokens',usage.get('input_tokens',0)),'completion_tokens':usage.get('outputTokens',usage.get('output_tokens',0)),'total_tokens':usage.get('totalTokens',usage.get('total_tokens',0))}}
                body=json.dumps(result).encode();self.send_response(200)
            except Exception as e:
                body=json.dumps({'error':type(e).__name__+': '+str(e)}).encode();self.send_response(502)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
    print('Model relay ready on loopback',a.port,flush=True)
    try:server.serve_forever()
    finally:server.server_close()
if __name__=='__main__':main()
