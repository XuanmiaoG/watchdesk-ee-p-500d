import json,time,os
from pathlib import Path

class TraceLog(list):
    def append(self,item):
        super().append(item)
        if path:=os.getenv("ONCALL_TRACE_FILE"):
            with Path(path).open("a") as f: f.write(json.dumps(item)+"\n")


class Agent:
    def __init__(self,model,tools,max_steps=40): self.model=model;self.tools=tools;self.max_steps=max_steps
    def run(self,question,baseline=False,context=None):
        history=[{'role':'user','content':question}]
        if context is not None: history.append({'role':'tool','name':'provided_context','content':context})
        trace=TraceLog();tokens=0;turns=0;answer='';completed=False
        for step in range(1,(1 if baseline else self.max_steps)+1):
            start=time.perf_counter()
            decision,usage=self.model.decide(history,{} if baseline else self.tools.specs())
            count=usage.get('totalTokens',usage.get('total_tokens'))
            if not isinstance(count,int): raise ValueError('Missing measured total token count')
            tokens+=count;turns+=1
            trace.append({'kind':'model','step':step,'input':list(history),'output':decision,'usage':usage,'seconds':time.perf_counter()-start})
            history.append({'role':'assistant','content':decision})
            if decision['action']=='final':
                if not baseline and hasattr(self.tools,'can_finish') and not self.tools.can_finish():
                    history.append({'role':'tool','name':'workflow','content':self.tools.finish_requirement() if hasattr(self.tools,'finish_requirement') else 'Required conductor stages are not submitted. Check status, investigate, and submit the remaining stages before final.'})
                    continue
                answer=decision['answer'];completed=True;break
            if baseline: raise ValueError('Non-agentic baseline attempted a tool call')
            name=decision['action'];start=time.perf_counter()
            try:
                if name not in self.tools.specs(): raise ValueError('Tool unavailable')
                args=json.loads(decision['arguments'])
                if not isinstance(args,dict): raise ValueError('Tool arguments must be an object')
                result=self.tools.call(name,args);error=False
            except Exception as e: result={'error':str(e)};error=True
            trace.append({'kind':'tool','name':name,'arguments':decision['arguments'],'output':result,'error':error,'seconds':time.perf_counter()-start})
            history.append({'role':'tool','name':name,'content':result})
        return {'answer':answer,'turns':turns,'tokens':tokens,'trace':trace,'completed':completed,'backend':self.model.backend,'model':self.model.model}
