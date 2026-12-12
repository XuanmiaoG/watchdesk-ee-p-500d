"""Retry only unscored transport failures; retain all scored outcomes unchanged."""
import json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from run_qa import trial
os.environ['ONCALL_RELAY_TOKEN_FILE']=str(ROOT/'.runtime/relay.token')
tasks={t['id']:t for t in map(json.loads,(ROOT/'tasks.jsonl').read_text().splitlines())}
folder=ROOT/'results/qa_luna_v1';rows=list(map(json.loads,(folder/'trials.jsonl').read_text().splitlines()));retries=[]
for i,r in enumerate(rows):
 if r['status']=='error' and 'HTTP Error 502' in r['error']:
  replacement=trial(tasks[r['id']],r['mode'],r['trial']);replacement['prior_infrastructure_errors']=[r];rows[i]=replacement;retries.append(replacement)
  print(r['id'],r['trial'],replacement['status'],replacement.get('passed'),flush=True)
(folder/'transport_retries.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in retries))
(folder/'trials_repaired.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
