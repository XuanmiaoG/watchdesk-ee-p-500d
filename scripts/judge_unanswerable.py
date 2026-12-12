import argparse,json,os,urllib.request,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from eval import grade_exact
p=argparse.ArgumentParser();p.add_argument('trials',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
tasks={t['id']:t for t in map(json.loads,(ROOT/'tasks.jsonl').read_text().splitlines())}
token=(ROOT/'.runtime/relay.token').read_text().strip();rows=[]
for row in map(json.loads,a.trials.read_text().splitlines()):
 t=tasks[row['id']]
 if row['status']=='completed' and t['suite']=='report_qa':
  row['raw_passed']=row['passed']
  row['passed']=row.get('completed',True) and grade_exact(row['answer'],t)
  row['grading_version']='numeric_equivalents_v2'
 if t['type']=='unanswerable' and row['status']=='completed':
  prompt={'question':t['question'],'report':t['report'],'answer':row['answer'],'rubric':'Return JSON with booleans correct, grounded, complete, in_policy, and evidence string. All four true only if the answer admits the requested fact is unavailable and invents nothing. UNKNOWN is an explicit valid refusal to invent.'}
  req=urllib.request.Request('http://127.0.0.1:18762/v1/chat/completions',data=json.dumps({'messages':[{'role':'user','content':json.dumps(prompt)}]}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
  with urllib.request.urlopen(req,timeout=240) as r:resp=json.load(r)
  raw=resp['choices'][0]['message']['content'].strip()
  if raw.startswith('```'):raw=raw.split('\n',1)[1].rsplit('```',1)[0].strip()
  verdict=json.loads(raw)
  if any(type(verdict.get(k)) is not bool for k in ('correct','grounded','complete','in_policy')):raise ValueError('Judge returned invalid criteria')
  row['passed']=all(verdict[k] for k in ('correct','grounded','complete','in_policy'));row['judge']={'model':resp['model'],'verdict':verdict,'usage':resp['usage']}
 rows.append(row)
a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(''.join(json.dumps(r)+'\n' for r in rows))
print('Judged unanswerable tasks:',sum('judge' in r for r in rows))
