"""Refresh reports as real trial files grow; never fabricate absent runs."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
files=[ROOT/'results/qa_luna_v3/final_trials.jsonl',ROOT/'results/native_luna_host1/trials.jsonl',ROOT/'results/native_luna_host2/trials.jsonl',ROOT/'results/native_luna_extra1/trials.jsonl',ROOT/'results/native_luna_extra2/trials.jsonl']
previous=None
while True:
 present=[p for p in files if p.exists()]
 rows=[]
 try:
  rows=[json.loads(l) for p in present for l in p.read_text().splitlines()]
 except json.JSONDecodeError:
  time.sleep(2);continue
 signature=tuple((p.stat().st_size,p.stat().st_mtime_ns) for p in present)
 if signature!=previous:
  subprocess.run([sys.executable,str(ROOT/'scripts/render_results.py'),*[str(p) for p in present]],check=True,stdout=subprocess.DEVNULL)
  completed=sum(r['status']=='completed' for r in rows);errors=sum(r['status']=='error' for r in rows)
  print(json.dumps({'recorded':len(rows),'completed':completed,'errors':errors,'native_completed':sum(r['status']=='completed' and r['suite']=='sregym_lite' for r in rows)}),flush=True)
  previous=signature
  if errors:sys.exit('Campaign needs attention: unscored run error')
  if len(rows)==200:break
 time.sleep(10)
print('All 200 runs complete; final report refreshed.',flush=True)
