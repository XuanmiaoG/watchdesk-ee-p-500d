"""Produce a submission-ready text table from measured trial files only."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from eval import summarize
p=argparse.ArgumentParser();p.add_argument('trials',type=Path,nargs='+');p.add_argument('--out',type=Path,default=ROOT/'report/results.txt');a=p.parse_args()
rows=[json.loads(l) for path in a.trials for l in path.read_text().splitlines()]
keys=[(r['id'],r['mode'],r['trial']) for r in rows]
if len(keys)!=len(set(keys)):raise ValueError('Duplicate trial keys; do not mix experiments')
models={r.get('model') for r in rows if r['status']=='completed'}
if models!={'gpt-5.6-luna'}:raise ValueError(f'Unexpected model mixture: {models}')
tasks=[json.loads(l) for l in (ROOT/'tasks.jsonl').read_text().splitlines()]
summary=summarize(rows,tasks)
lines=['EE P 500D — On-call agent evaluation','Model: gpt-5.6-luna','Status: '+('COMPLETE' if all(summary[f'{m}/all']['complete'] for m in ['agent','baseline']) else 'PARTIAL — missing/incomplete runs are not scored'),'', 'System / suite | Completed/planned | Accuracy | Avg turns | Avg latency s | P95 latency s | Avg tokens | pass@3 | pass^3']
fmt=lambda x:'N/A' if x is None else f'{x:.4f}'
for key,r in summary.items():
 lines.append(' | '.join([key,f"{r['completed_runs']}/{r['planned_runs']}",*[fmt(r[k]) for k in ['accuracy_completed','avg_turns','avg_latency','p95_latency','avg_tokens','pass_at_3','pass_pow_3']]]))
lines+=['','Flipping tasks: '+', '.join(summary['agent/all']['flip_tasks']), '', 'Method notes: QA reports are synthetic authored fixtures. Exact answers use reference containment with word boundaries (slide 56), accepting equivalent digit/number-word forms uniformly. This grader correction followed inspection of two-versus-2 false negatives; original judgments remain in raw_passed and raw trial files. Unanswerable tasks use a four-criterion Luna rubric judge; UNKNOWN is the explicit valid answer contract. Native task success requires both official diagnosis and mitigation oracles. Native concurrency increased from two to four isolated four-node clusters across the same two hosts; task-level timing includes shared-host contention and is not a controlled speed comparison. Attempts interrupted by infrastructure failures are excluded under the preexisting requirement for both oracle results, regardless of partial diagnosis outcome; original partial traces, including an incorrect diagnosis, are retained. One baseline preflight was excluded after a stage-transition synchronization bug prevented mitigation submission; its original trace is retained, and all formal baselines use the corrected synchronization with no extra model calls. QA latency is end-to-end under four concurrent QA workers, sharing the relay with native tasks and includes relay/SDK overhead. Turns count agent/baseline model decisions. Native latency starts at agent execution and excludes deployment, fault propagation and teardown; oracle calls within that interval remain included. Recovered transport retries are recorded in per-decision usage (21 in QA); unavailable usage from failed requests is not estimated, so measured tokens can undercount total consumed usage. Grader model usage is stored separately and excluded from agent token totals. Token totals are measured SDK input plus output tokens, including scaffolding; do not compare to bare-model token costs. The QA evidence guard was developed after inspecting failures on this same set, so these are development-set results, not held-out generalization estimates. The judge uses the same model family; no human calibration is claimed.']
failed=next((r for r in rows if r.get('passed') is False and r['mode']=='agent' and r['suite']=='report_qa'),None)
if failed:
    t=next(t for t in tasks if t['id']==failed['id'])
    observed=any(s['kind']=='tool' and s.get('name') in {'read_report','search_reports'} and not s.get('error') for s in failed['trace'])
    explanation=('The agent exhausted its fixed decision budget without a valid final answer; repeated final attempts before reading evidence are rejected and still consume turns.' if not failed.get('completed',True) else ('The agent obtained report evidence but produced an answer that did not contain the expected reference.' if observed else 'The agent concluded without obtaining report evidence.'))
    lines+=['','Observed QA failure analysis:',f"In {failed['id']} trial {failed['trial']}, the answer was {failed['answer']!r}; the reference was {t['expected']!r}. {explanation} This run used {failed['turns']} model calls and remains a scored failure. The complete decisions and tool outputs are preserved in the trial JSONL."]
native_failure=next((r for r in rows if r.get('passed') is False and r['suite']=='sregym_lite' and r['mode']=='agent'),None)
if native_failure:
    official=native_failure['oracle_evidence']['row']
    lines+=['','Native failure analysis:',f"In {native_failure['id']} trial {native_failure['trial']}, the official diagnosis verdict was {official.get('Diagnosis.success')} and the mitigation verdict was {official.get('Mitigation.success')}. The recorded mitigation reason was {official.get('Mitigation.reason','see oracle evidence')}. For the CronJob task, the trace shows successful patch commands and deletion of old Jobs, but the official oracle's fresh Job did not complete within its 90-second verification window. The failure was in the repair/verification stage: command success and clearing old Jobs did not establish that new scheduled work could finish. The run is therefore a task failure despite a correct diagnosis. The original trace and official CSV fields are preserved in the trial artifact."]
a.out.parent.mkdir(parents=True,exist_ok=True)
a.out.write_text('\n'.join(lines)+'\n');a.out.with_suffix('.json').write_text(json.dumps(summary,indent=2))
print(a.out)
