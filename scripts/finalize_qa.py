import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'results/qa_luna_v3'
while True:
 try:rows=[json.loads(l) for l in (folder/'trials.jsonl').read_text().splitlines()]
 except (FileNotFoundError,json.JSONDecodeError):time.sleep(5);continue
 if any(r['status']=='error' for r in rows):raise RuntimeError('Unscored error requires inspection')
 if len(rows)==160:break
 time.sleep(10)
subprocess.run([sys.executable,str(ROOT/'scripts/judge_unanswerable.py'),str(folder/'trials.jsonl'),'--out',str(folder/'final_trials.jsonl')],check=True)
print('QA complete: 160 scored trials; rubric grading saved.',flush=True)
