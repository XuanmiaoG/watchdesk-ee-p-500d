'use strict';
const el = id => document.getElementById(id);
const make = (tag, value) => {const node=document.createElement(tag);node.textContent=value;return node;};
let catalog=[], history=[], busy=false, examples={}, nativeReplay, playback;
const task=()=>catalog.find(t=>t.id===el('case').value);
function notify(text){el('activity').hidden=false;el('status').textContent=text;}
function switchTab(name){
  for(const tab of ['desk','bench','pilot']) el(tab).hidden=tab!==name;
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('selected',b.dataset.tab===name));
}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
el('connect').onclick=()=>el('settings').showModal();
el('close').onclick=()=>el('settings').close();
el('config').onsubmit=e=>{e.preventDefault();el('settings').close();el('connect').textContent='API settings · configured';};
function selection(){
 const scope=el('scope').value;
 return scope==='single'?[task()]:catalog.filter(t=>scope==='all'||t.suite===scope);
}
function plan(){
 if(!catalog.length)return;
 const n=selection().length, mode=el('mode').value, reps=Number(el('trials').value);
 el('plan').textContent=n+' tasks · '+n*((mode==='agent'||mode==='both'?reps:0)+(mode==='baseline'||mode==='both'?1:0))+' API-backed trials. Each trial may make multiple billable model calls.';
}
['scope','mode','trials'].forEach(id=>el(id).onchange=plan);
function clearChat(){history=[];el('conversation').replaceChildren();}
function selectCase(){
 clearInterval(playback);
 const t=task(), native=t.suite==='sregym_lite';
 el('evidence').textContent=native?'Start a fresh incident on the dedicated Kubernetes worker. The official grader checks diagnosis and mitigation.':t.report;
 el('case-question').textContent=t.question;
 const pdf=el('report-pdf');
 pdf.hidden=native;
 if(native)pdf.removeAttribute('href');
 else pdf.href='/reports/'+encodeURIComponent(t.id)+'.pdf';
 el('source-label').textContent=native?'CLUSTER ENVIRONMENT':'SOURCE REPORT';
 showExample(t);
 el('caseid').textContent=t.id.toUpperCase()+'   /   '+(native?'SREGym Lite':'Incident report');
 el('question').value=t.question;el('question').readOnly=native;
 el('askbtn').textContent=native?'Run cluster incident ↗':'Investigate ↗';
 clearChat();plan();
}
el('case').onchange=selectCase;
const sampleAnswers = [
 ['Which release triggered the incident?', 'r42. The report says the error rate rose after release r42.'],
 ['What restored service?', 'Rolling back to r41. The same report says that rollback restored service.']
];
function showSample(index) {
 const list=el('sample-results');
 if(index===0)list.replaceChildren();
 const [question,answer]=sampleAnswers[index];
 const step=make('li','');
 step.append(make('strong',question),make('p',answer));
 list.append(step);
 el('sample-next').disabled=index!==0;
}
el('sample-first').onclick=()=>showSample(0);
el('sample-next').onclick=()=>showSample(1);
el('reset').onclick=clearChat;
function table(rows){
 const t=document.createElement('table');
 rows.forEach((r,i)=>{let tr=document.createElement('tr');r.forEach(s=>tr.append(make(i?'td':'th',String(s))));t.append(tr);});
 return t;
}
function showSummary(container,summary){
 const a=summary['agent/all'],b=summary['baseline/all'];
 const fmt=(n,style)=>n==null?'—':style==='pct'?(100*n).toFixed(1)+'%':n.toLocaleString('en-US',{maximumFractionDigits:2});
 const metrics=[['Accuracy','accuracy_completed','pct'],['Average turns','avg_turns'],['Average tokens','avg_tokens'],['Average latency (s)','avg_latency'],['p95 latency (s)','p95_latency'],['pass@3','pass_at_3','pct'],['pass^3','pass_pow_3','pct']];
 container.replaceChildren(table([['Metric','Agent','Baseline'],...metrics.map(([s,k,f])=>[s,fmt(a[k],f),fmt(b[k],f)])]));
 if(a.complete_three_trial_tasks)container.append(make('p','Changing outcomes: '+(a.flip_tasks.join(', ')||'None')));
}
const actionNames={list_reports:'List available reports',read_report:'Read the source report',search_reports:'Search the incident reports',evidence_guard:'Evidence check',final:'Return the answer'};
function traceView(row){
 const timeline=make('ol','');timeline.className='timeline';
 const add=(title,detail,tag)=>{
   const li=make('li','');li.append(make('small',tag),make('strong',title));
   if(detail)li.append(make('p',detail));timeline.append(li);
 };
 if(row.mode==='baseline' && row.id.startsWith('qa'))add('Receive the incident report','The harness supplied the full report in the single model request.','INPUT');
 for(const step of row.steps){
   let args={};try{args=JSON.parse(step.arguments||'{}');}catch{}
   const heading=(actionNames[step.tool]||step.tool)+(args.query?' · “'+args.query+'”':args.id?' · '+args.id.toUpperCase():'');
   let observation=step.result;
   if(Array.isArray(observation))observation=observation.map(v=>typeof v==='string'?v:(v.id+' · '+v.text)).join(' / ')||'No matches.';
   else if(observation && typeof observation==='object')observation=JSON.stringify(observation);
   add(heading,observation===undefined?'':String(observation),(step.turn?'TURN '+step.turn+' · ':'')+(step.tool==='evidence_guard'?'GUARDRAIL':step.error?'TOOL ERROR':'ACTION / OBSERVATION'));
 }
 add(row.answer||'No final answer recorded','',row.id.startsWith('qa')?'FINAL ANSWER':'OFFICIAL VERDICT');
 return timeline;
}
function showExample(t){
 if(t.id===nativeReplay?.id){showNativeReplay();return;}
 el('replay-title').textContent='How the agent answered';
 const pair=examples[t.id];el('replay').hidden=!pair;if(!pair)return;
 const a=pair.agent,b=pair.baseline,c=el('walkthrough');c.replaceChildren(traceView(a));
 if(t.id==='qa01')c.append(make('p','Evidence summary: errors rose after r42. The rollback to r41 restored service. The question asks for the triggering release, so the supported answer is r42.'));
 if(t.id==='qa39')c.append(make('p','Evidence summary: the report gives a recovery time but does not name a responder. UNKNOWN is supported.'));
 c.append(table([['Recorded trial','Agent','One-call baseline'],['Answer',a.answer,b.answer],['Model turns',a.turns,b.turns],['Latency',a.seconds.toFixed(1)+' s',b.seconds.toFixed(1)+' s'],['Tokens',a.tokens.toLocaleString(),b.tokens.toLocaleString()]]));
 c.append(make('p','The baseline received the report directly. The agent retrieved evidence with tools.'));
}
el('featured').onclick=()=>{
 el('case').value='sre06';selectCase();location.hash='sre06-replay';el('replay').scrollIntoView();
};
function showNativeReplay(){
 const r=nativeReplay,g=r.grade;
 const chapters=[
  ['Injected fault','Astronomy Shop routed internal recommendation requests only to endpoints on the caller’s node. The frontend ran on worker2, while the only recommendation endpoint ran on worker. The frontend therefore timed out even though the backend pod was ready.',1,3],
  ['Find the broken request','The agent mapped pods to nodes and inspected frontend logs. Requests to port 8080 timed out. The recommendation endpoint still existed.',4,10],
  ['Explain the failure','The agent checked the backend, network policies and Service configuration. The Local traffic policy explained why a healthy backend was unreachable from the frontend node.',11,16],
  ['Apply and inspect the repair','The agent changed the recommendation Service policy from Local to Cluster and read the value back. Its own in-container probes were inconclusive because the client binaries were missing.',17,20],
  ['Verify with the official grader','The diagnosis grader accepted the fault location and mechanism. The mitigation grader observed Cluster and a successful probe from '+g['Mitigation.probe_node']+'. Both checks passed.',21,22]
 ];
 el('replay').hidden=false;el('replay-title').textContent='Why a healthy recommendation pod was unreachable';
 const c=el('walkthrough');c.replaceChildren();
 c.append(make('p','SRE06 · Astronomy Shop · '+r.turns+' model turns · '+r.seconds.toFixed(1)+' seconds in the original run. Five chapters replay the recorded evidence.'));
 const panel=make('div','');panel.className='replay-panel';
 const controls=make('div','');controls.className='actions replay-controls';
 const back=make('button','Previous'),play=make('button','Play replay'),next=make('button','Next');play.className='primary';
 controls.append(back,play,next);c.append(panel,controls);
 let current=0;
 function stop(){clearInterval(playback);play.textContent='Play replay';}
 function render(){
  const [name,desc,first,last]=chapters[current];panel.replaceChildren(make('small','CHAPTER '+(current+1)+' OF 5  /  TURNS '+first+'–'+last),make('h3',name),make('p',desc));
  for(const step of r.steps.filter(s=>s.excerpt && s.turn>=first && s.turn<=last))panel.append(make('pre',step.excerpt));
  if(current===4)panel.append(table([['Official check','Recorded value'],['Diagnosis passed',g['Diagnosis.success']],['Diagnosis score',g['Diagnosis.composite_score']],['Service policy',g['Mitigation.internalTrafficPolicy']],['Probe node',g['Mitigation.probe_node']],['Probe succeeded',g['Mitigation.probe_ok']],['Mitigation passed',g['Mitigation.success']]]));
  back.disabled=current===0;next.disabled=current===4;
 }
 back.onclick=()=>{stop();current--;render();};next.onclick=()=>{stop();current++;render();};
 play.onclick=()=>{if(play.textContent==='Pause'){stop();return;}if(current===4)current=0;render();play.textContent='Pause';playback=setInterval(()=>{current++;render();if(current===4)stop();},6500);};render();
 const all=make('details','');all.className='result';all.append(make('summary','Inspect every turn in the original trace ('+r.turns+')'));
 const list=make('ol','');list.className='timeline';
 for(const step of r.steps){const li=make('li','');li.append(make('small','TURN '+step.turn+' · '+step.tool),make('strong',step.title),make('p',step.observation));if(step.request)li.append(make('code',step.request));if(step.excerpt)li.append(make('pre',step.excerpt));list.append(li);}
 all.append(list);c.append(all,make('p','Across the pilot, the agent passed '+r.agentPasses+'/3 runs on SRE06. The one-call baseline '+(r.baselinePassed?'passed':'failed')+' its single run.'));
}
function resultNode(row,question,expanded=false){
 const d=make('details','');d.className='result';d.open=expanded;
 const q=question||catalog.find(t=>t.id===row.id)?.question||row.id;
 d.append(make('summary',row.id.toUpperCase()+' · '+q+' · '+row.mode+' · trial '+row.trial+' · '+(row.passed===undefined?'Answered':row.passed?'Passed':'Failed')));
 d.append(traceView(row),make('small',row.turns+' turns · '+row.tokens.toLocaleString()+' tokens · '+row.seconds.toFixed(1)+' seconds'));
 return d;
}
function lock(on){busy=on;for(const id of ['run','askbtn','case','reset']) el(id).disabled=on;}
async function start(payload,isChat){
 if(busy)return;
 if(!el('key').value.trim()){el('settings').showModal();return;}
 lock(true);notify('Starting run…');el('rows').replaceChildren();el('summary').replaceChildren();el('progress').value=0;
 let rendered=0;
 try{
  const res=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+el('key').value.trim()},body:JSON.stringify({...payload,model:el('model').value.trim()})});
  const handle=await res.json();if(!res.ok)throw Error(handle.error);
  while(true){
   await new Promise(resolve=>setTimeout(resolve,1300));
   const response=await fetch('/api/jobs/'+handle.job);
   if(!response.ok)throw Error('Run status is unavailable.');
   const job=await response.json();
   notify(job.status==='complete'?'Run complete':job.status==='error'?'Run stopped':job.current);
   el('progress').max=job.total;el('progress').value=job.rows.length;
   for(const row of job.rows.slice(rendered)){
    el('rows').append(resultNode(row,payload.question));
    if(isChat){
     history.push({question:payload.question,answer:row.answer});
     el('conversation').append(resultNode(row,payload.question,true));
     el('question').value='';el('question').placeholder='Ask a follow-up about this incident…';
    }
   }
   rendered=job.rows.length;
   if(job.status==='error')throw Error(job.error);
   if(job.status==='complete'){if(job.summary)showSummary(el('summary'),job.summary);break;}
  }
 }catch(e){notify(e.message);}finally{lock(false);}
}
el('ask').onsubmit=e=>{e.preventDefault();const t=task(),qa=t.suite==='report_qa';
 start({ids:[t.id],modes:['agent'],trials:1,...(qa?{question:el('question').value.trim(),history:history.slice(-8)}:{})},qa);};
el('run').onclick=()=>start({ids:selection().map(t=>t.id),modes:el('mode').value==='both'?['agent','baseline']:[el('mode').value],trials:Number(el('trials').value)},false);
async function init(){
 const data=await (await fetch('/api/catalog')).json();catalog=data.tasks;
 el('lab').textContent=data.native?'●  SREGym worker configured':'○  Report worker only';
 for(const t of catalog){const o=make('option',t.id.toUpperCase()+' · '+(t.problem_id||t.question));o.value=t.id;el('case').append(o);}
 const pilot=await (await fetch('/pilot.json')).json();examples=pilot.examples||{};nativeReplay=pilot.nativeReplay;if(location.hash==='#sre06-replay')el('case').value='sre06';selectCase();if(location.hash==='#sre06-replay')el('replay').scrollIntoView();showSummary(el('past'),pilot);
}
init().catch(()=>notify('Could not load the task catalog.'));
