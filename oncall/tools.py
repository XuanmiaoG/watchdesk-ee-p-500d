import json, os, re, subprocess, time, urllib.request
from pathlib import Path

class Reports:
    def __init__(self,reports): self.reports=reports;self.observed=not bool(reports)
    def can_finish(self):return self.observed
    def finish_requirement(self):return 'Read the incident report using read_report or a successful search_reports before answering. An empty search alone does not prove the answer is unavailable; list and read the reports.'
    def specs(self):
        return {'list_reports':'{} -> available report IDs','read_report':'{"id": string} -> complete report','search_reports':'{"query": string} -> matching report excerpts'}
    def call(self,name,args):
        if name=='list_reports': return list(self.reports)
        if name=='read_report':
            result=self.reports[args['id']];self.observed=True;return result
        if name=='search_reports':
            q=args['query'].casefold().split()
            result=[{'id':k,'text':v} for k,v in self.reports.items() if any(w in v.casefold() for w in q)]
            if result:self.observed=True
            return result
        raise ValueError('Unknown report tool')

class SREGym:
    """Use only conductor-provided agent kubeconfig, never the user's default cluster."""
    def __init__(self,url,kubeconfig,context=None):
        self.url=url.rstrip('/'); self.kubeconfig=str(Path(kubeconfig).resolve()); self.context=context
        if not Path(self.kubeconfig).is_file(): raise ValueError('Agent kubeconfig does not exist')
        self.app=self.http('/get_app'); self.namespaces=self.app.get('namespaces') or [self.app['namespace']]
        self.submissions=[]
    def http(self,path,payload=None):
        body=None if payload is None else json.dumps(payload).encode()
        req=urllib.request.Request(self.url+path,data=body,headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req,timeout=360 if payload else 20) as r: return json.load(r)
    def can_finish(self):
        return set(self.app.get('stages',[])).issubset({x['stage'] for x in self.submissions})
    def specs(self):
        return {'status':'{} -> current conductor stage','kubectl':'{"args": [string], "namespace": string} -> kubectl output; get/describe/logs/top/events and targeted patch/set/rollout/scale/delete supported; exec POD -- COMMAND runs only inside an application pod. Do not supply context, kubeconfig, server, credentials, filenames or namespace flags. No shell.','submit':'{"stage":"diagnosis"|"mitigation", "solution":string} -> official stage submission; diagnosis explains cause; mitigation must be empty after repair. Call final only after both required stages are submitted.'}
    def kubectl(self,args,namespace):
        if namespace not in self.namespaces: raise ValueError('Namespace is outside benchmark application')
        if not isinstance(args,list) or not args or any(not isinstance(x,str) for x in args): raise ValueError('args must be a nonempty string list')
        if args[0] not in {'get','describe','logs','top','events','patch','set','rollout','scale','delete','wait','exec'}: raise ValueError('Unsupported kubectl verb')
        # Explicit flag allowlist: no arbitrary file reads, plugins, cluster overrides, or credentials.
        allowed={'-o','--output','--tail','--since','--timestamps','--previous','-p','--patch','--type','--replicas','--timeout','--for','--field-selector','-l','--selector','--all','--ignore-not-found','--grace-period','--revision','--limit-bytes','--max-log-requests','-c','--container'}
        control=args
        if args[0]=='exec':
            if '--' not in args: raise ValueError('exec requires an explicit -- command separator')
            boundary=args.index('--')
            if boundary<2 or boundary==len(args)-1: raise ValueError('exec requires a pod and command')
            control=args[:boundary]
        for arg in control[1:]:
            if arg.startswith('-') and arg.split('=')[0] not in allowed: raise ValueError(f'Unsupported kubectl flag: {arg.split("=")[0]}')
        if any(x in {'--raw','nodes','node','namespaces','namespace','ns','clusterroles','clusterrolebindings'} for x in control): raise ValueError('Cluster-wide access is not supported')
        command=['kubectl','--kubeconfig',self.kubeconfig,'--namespace',namespace,'--request-timeout=30s']
        if self.context: command+=['--context',self.context]
        proc=subprocess.run(command+args,text=True,capture_output=True,timeout=45)
        # Raw Secret data is not a useful observation; agents can use describe for metadata.
        stdout=proc.stdout[:24000]
        if args[0]=='get' and any(x.split('/')[0].lower() in {'secret','secrets'} for x in args): stdout='Secret data suppressed. Use describe for metadata.'
        return {'returncode':proc.returncode,'stdout':stdout,'stderr':proc.stderr[:4000]}
    def call(self,name,args):
        if name=='status': return self.http('/status')
        if name=='kubectl': return self.kubectl(args['args'],args.get('namespace',self.app['namespace']))
        if name=='submit':
            stage=args['stage'];current=self.http('/status')['stage']
            if stage not in {'diagnosis','mitigation'} or stage!=current: raise ValueError(f'Current stage is {current}')
            solution=args.get('solution','')
            if stage=='mitigation' and solution: raise ValueError('Mitigation submission must be empty')
            result=self.http('/submit',{'stage':stage,'solution':solution})
            self.submissions.append({'stage':stage,'response':result});return result
        raise ValueError('Unknown SREGym tool')
