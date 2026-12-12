"""Run the 40 QA tasks, three agent trials and one direct baseline each."""
import concurrent.futures,json,os,time,argparse
from pathlib import Path
from oncall.agent import Agent
from oncall.model import Model
from oncall.tools import Reports
from eval import summarize,grade_exact
ROOT=Path(__file__).resolve().parent

def trial(task,mode,n):
    row={'id':task['id'],'suite':'report_qa','mode':mode,'trial':n};start=time.perf_counter();model=None
    try:
        model=Model('relay');tools=Reports({task['id']:task['report']})
        result=Agent(model,tools,8).run(task['question']+'\n'+task['answer_format'],mode=='baseline',task['report'] if mode=='baseline' else None)
        row.update(result,status='completed',passed=result['completed'] and grade_exact(result['answer'],task))
    except Exception as e:row.update(status='error',error=str(e),passed=None)
    finally:
        if model:model.close()
    row['seconds']=time.perf_counter()-start
    return row

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'results/qa_luna_v1');p.add_argument('--workers',type=int,default=4);a=p.parse_args()
    os.environ.setdefault('ONCALL_RELAY_TOKEN_FILE',str(ROOT/'.runtime/relay.token'))
    tasks=[json.loads(l) for l in (ROOT/'tasks.jsonl').read_text().splitlines() if json.loads(l)['suite']=='report_qa']
    a.out.mkdir(parents=True,exist_ok=True);path=a.out/'trials.jsonl'
    rows=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
    done={(r['id'],r['mode'],r['trial']) for r in rows}
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures=[pool.submit(trial,t,m,n) for t in tasks for m in ('agent','baseline') for n in range(1,4 if m=='agent' else 2) if (t['id'],m,n) not in done]
        for f in concurrent.futures.as_completed(futures):
            r=f.result();rows.append(r)
            with path.open('a') as out:out.write(json.dumps(r)+'\n')
            (a.out/'summary.json').write_text(json.dumps(summarize(rows,tasks),indent=2))
            print(len(rows),r['id'],r['mode'],r['trial'],r['status'],r['passed'],flush=True)
if __name__=='__main__':main()
