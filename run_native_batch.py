"""Evaluate selected native tasks sequentially on one prepared host."""
import argparse,json,os,time
from pathlib import Path
from oncall.native import run_native
from eval import summarize
ROOT=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser();p.add_argument('--host',required=True);p.add_argument('--address');p.add_argument('--mode',choices=['agent','baseline','both'],default='both');p.add_argument('--remote-root',default='/mnt/ssd/watchdesk');p.add_argument('--ids',nargs='+',required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 os.environ['ONCALL_SSH_HOST']=a.host
 os.environ['ONCALL_REMOTE_ROOT']=a.remote_root
 if a.address:os.environ['ONCALL_SSH_ADDRESS']=a.address
 os.environ['ONCALL_NATIVE_JOBS_DIR']=str(a.out/'remote_jobs')
 tasks=[t for t in map(json.loads,(ROOT/'tasks.jsonl').read_text().splitlines()) if t['id'] in a.ids]
 if len(tasks)!=len(a.ids) or any(t['suite']!='sregym_lite' for t in tasks):raise ValueError('Select unique native task IDs')
 a.out.mkdir(parents=True,exist_ok=True);path=a.out/'trials.jsonl'
 rows=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
 done={(r['id'],r['mode'],r['trial']) for r in rows}
 for t in tasks:
  for mode in (('agent','baseline') if a.mode=='both' else (a.mode,)):
   for trial in range(1,4 if mode=='agent' else 2):
    if (t['id'],mode,trial) in done:continue
    print('START',t['id'],mode,trial,flush=True);start=time.perf_counter()
    public={k:t[k] for k in ['id','suite','question','problem_id','source_commit']}
    row={'id':t['id'],'suite':t['suite'],'mode':mode,'trial':trial,'host':a.host}
    try:
     result=run_native({'task':public,'mode':mode,'trial':trial,'reset_environment':True})
     row.update(result,status='completed',passed=result['oracle_pass'])
    except Exception as e:
     row.update(status='error',passed=None,error=str(e))
    row['wall_seconds']=time.perf_counter()-start;row['seconds']=row.get('agent_seconds',row['wall_seconds'])
    rows.append(row)
    with path.open('a') as f:f.write(json.dumps(row)+'\n')
    (a.out/'summary.json').write_text(json.dumps(summarize(rows,tasks),indent=2))
    print('END',t['id'],mode,trial,row['status'],row['passed'],flush=True)
    if row['status']=='error':raise RuntimeError('Stopped after an environment or adapter error; inspect before retrying.')
if __name__=='__main__':main()
