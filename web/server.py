"""English demo UI and API. Start with python -m web.server."""
import json
import math
import os
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from openai import APIError
from eval import summarize
from web.harness import APIModel, report_run
from web.native import environment, native_run

ROOT = Path(__file__).resolve().parents[1]
TASKS = {t["id"]:t for t in map(json.loads,(ROOT/"tasks.jsonl").read_text().splitlines())}
STATIC = ROOT/"web/static"
JOBS = {}
LOCK = threading.Lock()
SLOTS = threading.BoundedSemaphore(4)
NATIVE = threading.Lock()


def public_error(e):
    if isinstance(e, APIError):
        return {401:"The API key was rejected.",403:"This key cannot access the requested model.",
                404:"The model is unavailable for this API key.",429:"The API quota or rate limit was reached."}.get(getattr(e,"status_code",None),"OpenAI could not complete the request. Check model support and connection.")
    if isinstance(e, RuntimeError):
        return str(e)[:180]
    return "The run could not be completed."


def execute(job, ids, key, model, modes, trials, question, history):
    uses_lab = any(TASKS[i]["suite"]=="sregym_lite" for i in ids)
    native_lock = False
    client = None
    try:
        client = APIModel(key,model)
        # Validate access before starting a cluster or accepting a long batch.
        client.client.models.retrieve(model)
        if uses_lab:
            native_lock = NATIVE.acquire(blocking=False)
            if not native_lock:
                raise RuntimeError("Another cluster batch is running. Try again when it finishes.")
        rows=[]
        for task_id in ids:
            task = TASKS[task_id]
            for mode in modes:
                for trial in range(1,(trials if mode=="agent" else 1)+1):
                    with LOCK: job["current"]=f"{task_id} · {mode} · trial {trial}"
                    if task["suite"]=="report_qa":
                        row=report_run(client,task,mode,question,history)
                    else:
                        row=native_run(task,key,model,mode)
                    row.update(id=task_id,mode=mode,trial=trial,status="completed")
                    rows.append(row)
                    with LOCK: job["rows"].append(row)
        with LOCK:
            if question is None: job["summary"]=summarize(rows,[TASKS[i] for i in ids])
            job["status"]="complete"
    except Exception as e:
        with LOCK: job.update(status="error",error=public_error(e))
    finally:
        if native_lock: NATIVE.release()
        if client: client.close()
        with LOCK: job["finished"]=time.time()
        SLOTS.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def send_data(self,data,status=200,mime="application/json"):
        raw=data if isinstance(data,bytes) else json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        for k,v in {"Content-Type":mime,"Content-Length":str(len(raw)),"Cache-Control":"no-store",
                    "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer",
                    "Content-Security-Policy":"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"} .items():
            self.send_header(k,v)
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        route=urlsplit(self.path).path
        assets={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","application/javascript"),"/app.css":("app.css","text/css"),"/pilot.json":("pilot.json","application/json")}
        if route in assets:
            name,mime=assets[route];return self.send_data((STATIC/name).read_bytes(),mime=mime)
        match = re.fullmatch(r"/reports/(qa[0-9]{2})\.pdf", route)
        if match and match[1] in TASKS and TASKS[match[1]]["suite"] == "report_qa":
            return self.send_data((STATIC/"reports"/(match[1]+".pdf")).read_bytes(), mime="application/pdf")
        if route=="/api/catalog":
            return self.send_data({"native":bool(environment()),"tasks":[{k:v for k,v in t.items() if k in ("id","suite","question","report","problem_id")} for t in TASKS.values()]})
        if route.startswith("/api/jobs/"):
            with LOCK:
                job=JOBS.get(route.rsplit("/",1)[-1])
                if job: return self.send_data(job)
        self.send_data({"error":"Not found"},404)

    def do_POST(self):
        if self.path!="/api/jobs": return self.send_data({"error":"Not found"},404)
        try:
            if self.headers.get("Content-Type","").split(";")[0]!="application/json": raise ValueError("JSON required.")
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=32768: raise ValueError("Request too large.")
            req=json.loads(self.rfile.read(n))
            key=self.headers.get("Authorization","").removeprefix("Bearer ").strip()
            model=req.get("model","")
            if not key or len(key)>600: raise ValueError("Enter an OpenAI API key.")
            if not re.fullmatch(r"[a-zA-Z0-9._:-]{1,100}",model): raise ValueError("Enter a model ID.")
            ids=req["ids"]; modes=req["modes"]; trials=req.get("trials",1)
            if not isinstance(ids,list) or not ids or len(ids)>50 or len(set(ids))!=len(ids) or any(i not in TASKS for i in ids):raise ValueError("Select catalog tasks.")
            if modes not in (["agent"],["baseline"],["agent","baseline"]) or trials not in (1,3):raise ValueError("Invalid run settings.")
            native=any(TASKS[i]["suite"]=="sregym_lite" for i in ids)
            if native and not environment():raise ValueError("Connect a prepared SREGym worker to run these tasks.")
            question=req.get("question");history=req.get("history",[])
            if question is not None and (native or len(ids)!=1 or not isinstance(question,str) or not 0<len(question.strip())<=2000 or trials!=1):raise ValueError("Ask a question about one report.")
            if not isinstance(history,list) or len(history)>8 or any(not isinstance(h,dict) or set(h)!={"question","answer"} or any(not isinstance(v,str) or len(v)>4000 for v in h.values()) for h in history):raise ValueError("Invalid conversation.")
        except (ValueError,TypeError,KeyError,AttributeError) as e:return self.send_data({"error":str(e)[:180]},400)
        if not SLOTS.acquire(False):return self.send_data({"error":"All workers are busy."},429)
        jid=secrets.token_urlsafe(26)
        job={"status":"running","current":"Checking model access","rows":[],"total":len(ids)*sum(trials if m=="agent" else 1 for m in modes)}
        with LOCK:
            for j in list(JOBS):
                if JOBS[j].get("finished",math.inf)<time.time()-3600: del JOBS[j]
            JOBS[jid]=job
        threading.Thread(target=execute,args=(job,ids,key,model,modes,trials,question,history),daemon=True).start()
        self.send_data({"job":jid},202)


if __name__=="__main__":
    ThreadingHTTPServer(("127.0.0.1",int(os.getenv("PORT","8786"))),Handler).serve_forever()
