from eval import summarize

def test_three_trial_metrics_and_incomplete_groups():
 tasks=[{'id':'a','suite':'report_qa'},{'id':'b','suite':'report_qa'}]
 rows=[dict(id=i,suite='report_qa',mode='agent',trial=j+1,status='completed',passed=x,seconds=1,turns=1,tokens=10) for i,vals in [('a',[True,False,True]),('b',[True,True,True])] for j,x in enumerate(vals)]
 r=summarize(rows,tasks)['agent/all']
 assert r['pass_at_3']==1 and r['pass_pow_3']==.5 and r['flip_tasks']==['a'] and r['complete']
 r=summarize(rows[:-1],tasks)['agent/all']
 assert not r['complete'] and r['complete_three_trial_tasks']==1

def test_error_is_unscored_not_zero_or_success():
 tasks=[{'id':'a','suite':'report_qa'}]
 row=dict(id='a',suite='report_qa',mode='agent',trial=1,status='error',passed=None,seconds=1)
 r=summarize([row],tasks)['agent/all']
 assert r['accuracy_completed'] is None and r['errors']==1 and not r['complete']
