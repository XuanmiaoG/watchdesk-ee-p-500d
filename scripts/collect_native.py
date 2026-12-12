import csv,json,sys
from pathlib import Path
root=Path(sys.argv[1]);agent=sys.argv[2]
with (root/f'{agent}_ALL_results.csv').open() as f:rows=list(csv.DictReader(f))
if len(rows)!=1 or rows[0].get('run_status')!='complete':raise ValueError('Attempt has no complete official score')
row=rows[0];scores=[row.get('Diagnosis.success'),row.get('Mitigation.success')]
if any(x not in {'True','False'} for x in scores):raise ValueError('Missing oracle verdict')
files=list(root.rglob('oncall_result.json'))
if len(files)!=1:raise ValueError('Ambiguous result artifact')
r=json.loads(files[0].read_text());r.update(oracle_pass=all(x=='True' for x in scores),oracle_evidence={'csv':str(root/f'{agent}_ALL_results.csv'),'row':row,'commit':'3c117f91cb9d4eb073faed9bc138b0e5d761e2a1'})
print(json.dumps(r))
