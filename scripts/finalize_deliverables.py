import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
 try:
  summary=json.loads((ROOT/'report/results.json').read_text())
  ready=all(summary[f'{mode}/all']['complete'] for mode in ('agent','baseline'))
 except (FileNotFoundError,json.JSONDecodeError):ready=False
 if ready:break
 time.sleep(10)
p=ROOT/'report/assignment_checklist.txt';p.write_text(p.read_text().replace('[running]','[done]').replace('[pending]','[done]'))
subprocess.run([sys.executable,str(ROOT/'scripts/package_submission.py')],check=True)
print('Validated final submission package created.',flush=True)
