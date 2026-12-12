import argparse,json,os,sys
from pathlib import Path
from .model import Model
from .tools import Reports,SREGym
from .agent import Agent

def main():
    p=argparse.ArgumentParser(description='On-call report QA and SREGym incident agent')
    p.add_argument('--backend',choices=['codex','openai','relay'],default=os.getenv('ONCALL_BACKEND','codex'))
    p.add_argument('--model',default=os.getenv('ONCALL_MODEL'))
    p.add_argument('--effort',default='low')
    p.add_argument('--max-steps',type=int,default=40)
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('qa');q.add_argument('--report',type=Path,required=True);q.add_argument('--question',required=True);q.add_argument('--baseline',action='store_true')
    sub.add_parser('adapter')
    s=sub.add_parser('sregym');s.add_argument('--url',default='http://localhost:8000');s.add_argument('--kubeconfig',required=True);s.add_argument('--context')
    args=p.parse_args(); baseline=False;context=None
    if args.command=='adapter':
        request=json.load(sys.stdin);task=request['task'];baseline=request['mode']=='baseline'
        if task['suite']!='report_qa':
            from .native import run_native
            print(json.dumps(run_native(request)));return
        tools=Reports({task['id']:task['report']});question=task['question']+'\n'+task.get('answer_format','')
        if baseline:context=task['report']
    elif args.command=='qa':
        report=args.report.read_text();tools=Reports({args.report.name:report});question=args.question;baseline=args.baseline
        if baseline:context=report
    else:
        tools=SREGym(args.url,args.kubeconfig,args.context)
        question='Diagnose and repair this benchmark incident. Submit each stage to the conductor, then finish.\n'+json.dumps(tools.app)
    model=Model(args.backend,args.model,args.effort)
    try: result=Agent(model,tools,args.max_steps).run(question,baseline,context)
    finally:model.close()
    if args.command=='sregym':
        result['submissions']=tools.submissions
        result['grading_note']='Submission acceptance is not success. Read official upstream results for oracle outcomes.'
    print(json.dumps(result))
    if not result['completed']: sys.exit(2)
if __name__=='__main__':main()
