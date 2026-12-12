"""One command: 150 agent + 50 baseline runs, rubric grading, final table.
Requires the two prepared CloudLab hosts, local relays, and SSH tunnels.
--collect-only attaches to an already running campaign without duplicating runs.
"""
import argparse,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collect-only',action='store_true')
    p.add_argument('--address1')
    p.add_argument('--host1', help='SSH user and host for worker one')
    p.add_argument('--address2')
    p.add_argument('--host2', help='SSH user and host for worker two')
    a=p.parse_args();children=[]
    qa=ROOT/'results/qa_luna_v3'
    native=[ROOT/'results'/name for name in ['native_luna_host1','native_luna_host2','native_luna_extra1','native_luna_extra2']]
    files=[qa/'trials.jsonl',*[x/'trials.jsonl' for x in native]]
    if not a.collect_only:
        if not a.host1 or not a.host2:
            p.error('Provide --host1 and --host2 for prepared cluster workers.')
        commands=[['run_qa.py','--workers','4','--out',str(qa)]]
        configurations=[(a.host1,a.address1,['sre01','sre02','sre03'],'/mnt/ssd/watchdesk'),(a.host2,a.address2,['sre06','sre07','sre08'],'/mnt/ssd/watchdesk'),(a.host1,a.address1,['sre04','sre05'],'/mnt/ssd/watchdesk-fast'),(a.host2,a.address2,['sre09','sre10'],'/mnt/ssd/watchdesk-fast')]
        for (host,address,ids,remote),out in zip(configurations,native):
            commands.append(['run_native_batch.py','--host',host,*(['--address',address] if address else []),'--remote-root',remote,'--ids',*ids,'--out',str(out)])
        children=[subprocess.Popen([sys.executable,'-u',*cmd],cwd=ROOT) for cmd in commands]
    last=None
    while True:
        rows=[]
        try:
            for f in files:
                if f.exists():rows += [json.loads(l) for l in f.read_text().splitlines()]
        except json.JSONDecodeError:
            time.sleep(2);continue
        keys={(r['id'],r['mode'],r['trial']) for r in rows}
        if len(keys)!=len(rows):raise RuntimeError('Duplicate trials; refuse to merge')
        if any(r['status']=='error' for r in rows):raise RuntimeError('Unscored infrastructure error: inspect trial artifacts before resuming')
        if len(rows)!=last:
            print(f'Completed {len(rows)}/200 scored runs',flush=True);last=len(rows)
        if len(rows)==200:break
        if any(c.poll() not in (None,0) for c in children):raise RuntimeError('Evaluation worker exited unsuccessfully')
        time.sleep(10)
    if not (qa/'final_trials.jsonl').exists():
        subprocess.run([sys.executable,'scripts/judge_unanswerable.py',str(files[0]),'--out',str(qa/'final_trials.jsonl')],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'scripts/render_results.py',str(qa/'final_trials.jsonl'),*[str(x) for x in files[1:]]],cwd=ROOT,check=True)
    for c in children:
        if c.wait()!=0:raise RuntimeError('Evaluation worker failed')
    print('All 200 scored runs and final rubric grading complete.',flush=True)
if __name__=='__main__':main()
