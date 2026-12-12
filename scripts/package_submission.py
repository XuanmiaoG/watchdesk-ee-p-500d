"""Package only validated final deliverables; exclude credentials and development runs."""
import hashlib,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from eval import summarize
paths=[ROOT/'results/qa_luna_v3/final_trials.jsonl',ROOT/'results/native_luna_host1/trials.jsonl',ROOT/'results/native_luna_host2/trials.jsonl',ROOT/'results/native_luna_extra1/trials.jsonl',ROOT/'results/native_luna_extra2/trials.jsonl']
rows=[json.loads(l) for p in paths for l in p.read_text().splitlines()]
tasks=list(map(json.loads,(ROOT/'tasks.jsonl').read_text().splitlines()))
assert len(rows)==200 and len({(r['id'],r['mode'],r['trial']) for r in rows})==200
assert all(r['status']=='completed' and r['model']=='gpt-5.6-luna' and r['trace'] for r in rows)
assert all(isinstance(r['tokens'],int) and isinstance(r['turns'],int) for r in rows)
assert sum('judge' in r for r in rows)==8
summary=summarize(rows,tasks)
assert summary['agent/all']['complete'] and summary['baseline/all']['complete']
files=[ROOT/n for n in ['README.md','requirements.txt','tasks.jsonl','eval.py','campaign.py','run_qa.py','run_native_batch.py','report/results.txt','report/results.json','report/assignment_checklist.txt','results/experiment.json','results/qa_luna_v3/code_manifest.json','results/tasks_at_run_start.jsonl','results/native_code_manifest.json','results/native_code_manifest_v2.json','results/native_code_manifest_v3.json','results/native_code_manifest_v4.json','results/native_baseline_preflight_error.json','results/native_baseline_preflight_trace.json','results/network_interruption_errors.json','results/interrupted_sre01_baseline.json','results/interrupted_sre06_trial3.json']]
# Raw cluster logs remain in the local experiment directory. The hand-in needs
# measured outcomes, metrics and the failure paragraph.
files=[p for p in files if 'preflight_trace' not in p.name and not p.name.startswith('interrupted_sre')]
fields=('id','suite','mode','trial','model','status','passed','turns','tokens','seconds')
trial_table=''.join(json.dumps({key:r[key] for key in fields})+'\n' for r in rows)
for folder,pattern in [('oncall','*.py'),('scripts','*.py'),('scripts','*.sh'),('tests','*.py'),('src','*.py'),('data','*.txt')]:files+=list((ROOT/folder).glob(pattern))
files=sorted(set(files));manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
out=ROOT/'submission';out.mkdir(exist_ok=True)
with zipfile.ZipFile(out/'eep500d_oncall_eval.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in files:z.write(p,p.relative_to(ROOT))
 z.writestr('report/scored_trials.jsonl',trial_table)
 manifest['report/scored_trials.jsonl']=hashlib.sha256(trial_table.encode()).hexdigest()
 z.writestr('SHA256SUMS.json',json.dumps(manifest,indent=2))
print(out/'eep500d_oncall_eval.zip')
