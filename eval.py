"""Evaluate adapters with independent processes, hidden references, and resumable traces.
Adapter protocol: JSON on stdin -> JSON on stdout; diagnostics on stderr.
Each adapter must provide answer, turns, tokens and trace; native tasks additionally
require oracle_pass (bool) and oracle_evidence from a fresh upstream environment.
"""
import argparse, json, math, re, statistics, subprocess, time, unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def normalize(s):
    return ' '.join(unicodedata.normalize('NFKC',s).strip().casefold().rstrip('.').split())

def grade_exact(answer,task):
    value=normalize(answer)
    expected=[task['expected'],*task.get('accepted_answers',[])]
    # Slide 56: answer contains expected. Boundaries prevent 2 matching 12.
    return any(re.search(r'(?<!\w)'+re.escape(normalize(e))+r'(?!\w)',value) is not None for e in expected)

def summarize(rows,tasks):
    output={}
    for mode in ('agent','baseline'):
        for suite in ('report_qa','sregym_lite','all'):
            selected=[t for t in tasks if suite=='all' or t['suite']==suite]
            ids={t['id'] for t in selected}
            rs=[r for r in rows if r['mode']==mode and r['id'] in ids]
            measured=[r for r in rs if r['status']=='completed']
            groups={i:[r for r in rs if r['id']==i] for i in ids}
            full=[g for g in groups.values() if len(g)==3 and all(r['status']=='completed' for r in g)] if mode=='agent' else []
            lat=sorted(r['seconds'] for r in measured)
            output[f'{mode}/{suite}']={
                'planned_runs':len(ids)*(3 if mode=='agent' else 1),'recorded_runs':len(rs),
                'completed_runs':len(measured),'errors':len(rs)-len(measured),
                'accuracy_completed':statistics.mean(r['passed'] for r in measured) if measured else None,
                'avg_turns':statistics.mean(r['turns'] for r in measured) if measured else None,
                'avg_tokens':statistics.mean(r['tokens'] for r in measured) if measured else None,
                'avg_latency':statistics.mean(lat) if lat else None,
                'p95_latency':lat[math.ceil(.95*len(lat))-1] if lat else None,
                'complete_three_trial_tasks':len(full),
                'pass_at_3':statistics.mean(any(r['passed'] for r in g) for g in full) if full else None,
                'pass_pow_3':statistics.mean(all(r['passed'] for r in g) for g in full) if full else None,
                'flip_tasks':sorted(g[0]['id'] for g in full if 0<sum(r['passed'] for r in g)<3),
                'complete':len(rs)==len(ids)*(3 if mode=='agent' else 1) and len(measured)==len(rs)
            }
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--agent',nargs='+',help='Executable and arguments for agent adapter')
    p.add_argument('--baseline',nargs='+',help='Executable and arguments for non-agentic adapter')
    p.add_argument('--suite',choices=['all','report_qa','sregym_lite'],default='all')
    p.add_argument('--out',type=Path,default=ROOT/'results'/'run')
    p.add_argument('--timeout',type=int,default=1200)
    p.add_argument('--validate',action='store_true')
    args=p.parse_args()
    tasks=[json.loads(l) for l in (ROOT/'tasks.jsonl').read_text().splitlines()]
    assert len(tasks)==50 and len({t['id'] for t in tasks})==50
    assert sum(t['suite']=='report_qa' for t in tasks)==40
    assert sum('edge_case' in t.get('tags',[]) for t in tasks)>=3
    assert sum(t['type']=='unanswerable' for t in tasks)>=2
    if args.validate:
        print('Valid: 50 unique tasks; 40 QA + 10 native; 4 edge cases; 2 unanswerable. Planned: 150 agent + 50 baseline runs.');return
    if not args.agent or not args.baseline: p.error('Supply both real adapter commands, or use --validate.')
    tasks=[t for t in tasks if args.suite=='all' or t['suite']==args.suite]
    args.out.mkdir(parents=True,exist_ok=True)
    path=args.out/'trials.jsonl'
    # New output directory per experiment prevents mixing models/configurations.
    if path.exists(): p.error('Output already contains trials. Choose a new --out directory.')
    rows=[]
    for mode,command,trials in [('agent',args.agent,3),('baseline',args.baseline,1)]:
        for task in tasks:
            for trial in range(1,trials+1):
                public={k:task[k] for k in ('id','suite','question','report','answer_format','problem_id','source_commit') if k in task}
                request={'task':public,'mode':mode,'trial':trial,'reset_environment':True}
                row={'id':task['id'],'suite':task['suite'],'mode':mode,'trial':trial}
                start=time.perf_counter()
                try:
                    proc=subprocess.run(command,input=json.dumps(request),capture_output=True,text=True,timeout=args.timeout)
                    row['stderr']=proc.stderr
                    if proc.returncode: raise RuntimeError(f'Adapter exit {proc.returncode}')
                    result=json.loads(proc.stdout)
                    for k in ('turns','tokens'):
                        if not isinstance(result.get(k),int) or result[k]<0: raise ValueError(f'Missing or invalid {k}')
                    if not isinstance(result.get('trace'),list) or not result['trace']: raise ValueError('Missing trace')
                    if task['type']=='native':
                        if type(result.get('oracle_pass')) is not bool or not result.get('oracle_evidence'): raise ValueError('Native task requires official oracle result and evidence')
                        passed=result['oracle_pass']
                    else:
                        if not isinstance(result.get('answer'),str): raise ValueError('Missing answer')
                        passed=grade_exact(result['answer'],task)
                    row.update(result,status='completed',passed=passed)
                except Exception as e:
                    row.update(status='error',error=str(e),passed=None)
                row['wall_seconds']=time.perf_counter()-start
                row['seconds']=row.get('agent_seconds',row['wall_seconds'])
                rows.append(row)
                with path.open('a') as f: f.write(json.dumps(row)+'\n')
                (args.out/'summary.json').write_text(json.dumps(summarize(rows,tasks),indent=2))
                print(mode,task['id'],trial,row['status'],row['passed'],flush=True)
    print('Saved traces and summary:',args.out)
if __name__=='__main__': main()
