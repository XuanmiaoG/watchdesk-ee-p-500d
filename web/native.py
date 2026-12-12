"""Run catalog incidents through the pinned upstream runner on a dedicated host."""
import csv
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import shlex
from web.gateway import gateway

ROOT = Path(__file__).resolve().parents[1]


def environment():
    path = os.environ.get("ONCALL_LAB_ROOT")
    if path:
        root = Path(path).resolve()
        if all((root / p).exists() for p in ["SREGym/.venv/bin/python","SREGym/main.py","kubeconfig","bin"]):
            return root


def native_run(task, key, model, mode):
    root = environment()
    if not root:
        raise RuntimeError("The SREGym worker is offline.")
    repo = root / "SREGym"
    python = repo / ".venv/bin/python"
    sha = subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()
    if sha != task["source_commit"]:
        raise RuntimeError("SREGym version differs from the task manifest.")
    with (root/"web-evaluation.lock").open("a") as lock, tempfile.TemporaryDirectory() as tmp, gateway(key,model) as (endpoint,token):
        fcntl.flock(lock, fcntl.LOCK_EX)
        agent = "oncall_web_" + mode
        registry = Path(tmp) / "agents.json"
        registry.write_text(json.dumps({"agents":[{
            "name":agent, "kickoff_command":shlex.join([str(python),"-m","web.cluster_driver"]),
            "kickoff_workdir":str(ROOT),"kickoff_env":{"ONCALL_MODE":mode},
            "container_isolation":False,"install_script":None}]}))
        env = dict(os.environ,OPENAI_API_KEY=token,JUDGE_API_KEY=token,
                   OPENAI_BASE_URL=endpoint,JUDGE_API_BASE=endpoint,
                   SREGYM_AGENT_REGISTRY=str(registry),KUBECONFIG=str(root/"kubeconfig"),
                   SREGYM_CACHE_DIR=str(root/"cache/sregym"),PATH=f"{root}/bin:{os.environ['PATH']}")
        before = set((repo/"results").glob("*"))
        proc = subprocess.run([str(python),"main.py","--agent",agent,"--model",model,
            "--judge-model","openai/"+model,"--judge-backend","api","--internet-access","open",
            "--profile","full","--problem",task["problem_id"],"--n-attempts","1","--agent-timeout","1800"],
            env=env,cwd=repo,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        dirs = set((repo/"results").glob("*"))-before
        files = [f for d in dirs for f in d.glob(agent+"_ALL_results.csv")]
        if proc.returncode or len(files)!=1:
            raise RuntimeError("The upstream cluster run did not finish.")
        with files[0].open() as stream:
            row, = csv.DictReader(stream)
        scores = [row.get(s+".success") for s in ("Diagnosis","Mitigation")]
        if row.get("run_status")!="complete" or any(s not in ("True","False") for s in scores):
            raise RuntimeError("The official grader returned an incomplete verdict.")
        trace, = files[0].parent.rglob("oncall_result.json")
        result = json.loads(trace.read_text())
        return {"answer":"Diagnosis: "+scores[0]+" · Mitigation: "+scores[1],
                "passed":scores==["True","True"],"turns":result["turns"],"tokens":result["tokens"],
                "seconds":result["agent_seconds"],"steps":[{"tool":s["name"]} for s in result["trace"] if s["kind"]=="tool"]}
