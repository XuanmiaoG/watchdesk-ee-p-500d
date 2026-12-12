"""SREGym registered agent entrypoint. Upstream owns reset, injection and grading."""
import json,os,time
from pathlib import Path
from .model import Model
from .tools import SREGym
from .agent import Agent

def wait_for_stage(tools, expected, timeout=360):
    deadline=time.monotonic()+timeout
    while True:
        stage=tools.http('/status')['stage']
        if stage==expected:return
        if time.monotonic()>=deadline:raise TimeoutError(f'Conductor did not reach {expected}; last stage {stage}')
        time.sleep(1)

def main(tools_class=None, model_factory=None):
    logs=Path(os.environ['AGENT_LOGS_DIR']);logs.mkdir(parents=True,exist_ok=True)
    os.environ['ONCALL_TRACE_FILE']=str(logs/'oncall_trace.jsonl')
    kube=os.environ['KUBECONFIG']
    host=os.getenv('API_HOSTNAME','localhost');port=os.getenv('API_PORT','8000')
    tools=(tools_class or SREGym)(f'http://{host}:{port}',kube)
    deadline=time.monotonic()+300
    while tools.http('/status')['stage'] not in {'diagnosis','mitigation'}:
        if time.monotonic()>deadline:raise TimeoutError('Conductor not ready')
        time.sleep(1)
    model=model_factory() if model_factory else Model(os.getenv('ONCALL_BACKEND','relay'),os.getenv('AGENT_MODEL_ID','gpt-5.6-luna'))
    measured_start=time.perf_counter()
    try:
        if os.getenv('ONCALL_MODE')=='baseline':
            snapshot={}
            for ns in tools.namespaces:
                snapshot[ns]={}
                for resource in ['pods','deployments','services','endpoints','events','jobs','cronjobs','configmaps','networkpolicies','limitranges','persistentvolumeclaims']:
                    snapshot[ns][resource]=tools.kubectl(['get',resource,'-o','yaml'],ns)
            q='One-shot incident baseline. Based ONLY on this snapshot, return action final and answer as a JSON string with diagnosis (string) and repairs (list of {args: list of kubectl arguments, namespace: string}). No tools, no followup. Preserve application functionality.\n'+json.dumps(tools.app)
            result=Agent(model,tools,1).run(q,True,snapshot)
            try:
                plan=json.loads(result['answer'])
                if not isinstance(plan,dict) or not isinstance(plan.get('diagnosis'),str) or not isinstance(plan.get('repairs'),list): raise ValueError('Invalid one-shot plan')
            except (ValueError,TypeError):
                plan={'diagnosis':result['answer'],'repairs':[]}
                result['plan_parse_failed']=True
            if tools.http('/status')['stage']=='diagnosis':
                tools.call('submit',{'stage':'diagnosis','solution':plan['diagnosis']})
                wait_for_stage(tools,'mitigation')
            for repair in plan['repairs']:
                start=time.perf_counter()
                try: output=tools.kubectl(repair['args'],repair['namespace'])
                except Exception as exc: output={'error':str(exc)}
                result['trace'].append({'kind':'tool','name':'kubectl','arguments':repair,'output':output,'seconds':time.perf_counter()-start,'baseline_open_loop':True})
            if tools.http('/status')['stage']=='mitigation':tools.call('submit',{'stage':'mitigation','solution':''})
        else:
            q='Diagnose and repair this isolated SREGym application. Submit diagnosis, then repair, verify and submit mitigation with empty solution. Finish after all required stages.\n'+json.dumps(tools.app)
            result=Agent(model,tools,60).run(q)
        if not result['completed']:
            result['budget_exhausted']=True
            stage=tools.http('/status')['stage']
            if stage=='diagnosis':
                tools.call('submit',{'stage':'diagnosis','solution':'Unable to establish a supported diagnosis within the agent step budget.'})
                wait_for_stage(tools,'mitigation')
            if tools.http('/status')['stage']=='mitigation':
                tools.call('submit',{'stage':'mitigation','solution':''})
            result['harness_finalization']='Submitted unfinished state for official failure grading; no successful repair claimed.'
        result['agent_seconds']=time.perf_counter()-measured_start
        result['submissions']=tools.submissions
        result['grading_note']='Official scores are in conductor CSV, not submission HTTP status.'
        (logs/'oncall_result.json').write_text(json.dumps(result,indent=2))
        expected=set(tools.app.get('stages',[]))
        if not expected.issubset({s['stage'] for s in tools.submissions}):raise RuntimeError('Agent exited without required submissions')
    finally:model.close()
if __name__=='__main__':main()
