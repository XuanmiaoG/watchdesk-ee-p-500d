"""Remote adapter: execute one upstream-managed attempt and return measured result."""
import csv,json,os,subprocess,sys,time,uuid
from pathlib import Path
root=Path(__file__).resolve().parent;repo=root/'SREGym'
request=json.load(sys.stdin);task=request['task'];mode=request['mode']
sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip()
if sha!=task['source_commit']:raise ValueError('SREGym commit does not match task manifest')
problem=task['problem_id']
# IDs are validated against the official registry before reaching the shell.
if not problem.replace('_','').isalnum():raise ValueError('Invalid problem ID')
agent='oncall' if mode=='agent' else 'oncall_baseline'
existing=set((repo/'results').glob('*'))
log=root/'logs'/f'run-{uuid.uuid4().hex}.log';started=time.perf_counter()
with log.open('w') as out:
 run=subprocess.run(['bash',str(root/'run_native.sh'),problem,agent,'1'],stdout=out,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
new=set((repo/'results').glob('*'))-existing
csvs=[f for d in new if d.is_dir() for f in d.glob(f'{agent}_ALL_results.csv')]
if run.returncode or len(csvs)!=1:raise RuntimeError(f'Upstream run failed or missing results; inspect {log}')
with csvs[0].open() as f:rows=list(csv.DictReader(f))
if len(rows)!=1:raise ValueError('Expected one official attempt')
row=rows[0]
if row.get('run_status')!='complete':raise RuntimeError('Official attempt is incomplete: '+json.dumps(row))
scores=[row.get('Diagnosis.success'),row.get('Mitigation.success')]
if any(x not in {'True','False'} for x in scores):raise RuntimeError('Official oracle has no boolean verdict')
files=list(csvs[0].parent.rglob('oncall_result.json'))
if len(files)!=1:raise RuntimeError('Missing or ambiguous measured agent trace')
result=json.loads(files[0].read_text())
result.update(oracle_pass=all(x=='True' for x in scores),oracle_evidence={'csv':str(csvs[0]),'row':row,'commit':sha},environment_seconds=time.perf_counter()-started)
print(json.dumps(result))
