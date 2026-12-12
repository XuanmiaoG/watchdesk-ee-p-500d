import json
from unittest.mock import Mock
import pytest
from oncall.agent import Agent
from oncall.tools import Reports,SREGym

class FakeModel:
    backend='test';model='fixture'
    def __init__(self,decisions):self.decisions=iter(decisions);self.inputs=[]
    def decide(self,history,tools):
        self.inputs.append(json.loads(json.dumps(history)))
        return next(self.decisions),{'total_tokens':10}
def decision(action,args=None,answer=''):return {'action':action,'arguments':json.dumps(args or {}),'answer':answer}
def test_report_tool_loop():
    m=FakeModel([decision('read_report',{'id':'a'}),decision('final',answer='r42')])
    r=Agent(m,Reports({'a':'release r42'})).run('Which release?')
    assert r['answer']=='r42' and r['tokens']==20 and r['turns']==2
    assert 'release r42' not in json.dumps(m.inputs[0])
    assert m.inputs[1][-1]['content']=='release r42'
def test_invalid_tool_recovers():
    m=FakeModel([decision('shell'),decision('final',answer='UNKNOWN')]);r=Agent(m,Reports({})).run('Question')
    assert r['trace'][1]['error'] and r['answer']=='UNKNOWN'
def test_baseline_has_no_tools():
    class Baseline(FakeModel):
        def decide(self,h,t):assert t=={};return super().decide(h,t)
    r=Agent(Baseline([decision('final',answer='r42')]),Reports({})).run('Question',True,'release r42')
    assert r['turns']==1 and len(r['trace'])==1
def test_budget_exhaustion_not_completed():
    r=Agent(FakeModel([decision('list_reports')]),Reports({}),1).run('Question')
    assert not r['completed']
def cluster():
    s=object.__new__(SREGym);s.namespaces=['hotel'];s.kubeconfig='/tmp/agent.config';s.context=None;return s
@pytest.mark.parametrize('args',[['get','pods','--kubeconfig=/tmp/evil'],['get','pods','-A'],['exec','pod','--context=other','--','sh'],['get','pods','--raw=/api'],['delete','namespaces','hotel'],['get','pods','-f','/tmp/gold']])
def test_reject_cluster_escape(args):
    with pytest.raises(ValueError):cluster().kubectl(args,'hotel')
def test_reject_wrong_namespace():
    with pytest.raises(ValueError):cluster().kubectl(['get','pods'],'production')
def test_kubectl_no_shell(monkeypatch):
    runner=Mock(return_value=Mock(returncode=0,stdout='pods',stderr=''));monkeypatch.setattr('oncall.tools.subprocess.run',runner)
    cluster().kubectl(['get','pods'],'hotel')
    argv=runner.call_args.args[0];assert argv[:3]==['kubectl','--kubeconfig','/tmp/agent.config'];assert not runner.call_args.kwargs.get('shell')
def test_submit_not_success(monkeypatch):
    s=cluster();s.submissions=[];s.http=Mock(side_effect=[{'stage':'diagnosis'},{'status':'200','stage':'diagnosis','message':'accepted'}])
    r=s.call('submit',{'stage':'diagnosis','solution':'cause'})
    assert 'oracle_pass' not in r and len(s.submissions)==1

def test_exact_contains_boundaries():
    from eval import grade_exact
    assert grade_exact('The signing certificate',{'expected':'signing certificate'})
    assert grade_exact('Partition 2',{'expected':'2'})
    assert grade_exact('Two',{'expected':'2','accepted_answers':['two']})
    assert not grade_exact('Partition 12',{'expected':'2'})

def test_exec_is_inside_explicit_application_namespace(monkeypatch):
    runner=Mock(return_value=Mock(returncode=0,stdout='ok',stderr=''));monkeypatch.setattr('oncall.tools.subprocess.run',runner)
    cluster().kubectl(['exec','worker','--','sh','-c','echo ok'],'hotel')
    argv=runner.call_args.args[0]
    assert '--namespace' in argv and argv[argv.index('--namespace')+1]=='hotel'
    assert argv[-6:]==['exec','worker','--','sh','-c','echo ok']

def test_premature_report_final_requires_evidence():
    m=FakeModel([decision('final',answer='UNKNOWN'),decision('read_report',{'id':'a'}),decision('final',answer='r42')])
    r=Agent(m,Reports({'a':'release r42'})).run('Which release?')
    assert r['answer']=='r42' and r['turns']==3

def test_empty_search_does_not_establish_unanswerability():
    reports=Reports({'a':'release r42'})
    assert reports.call('search_reports',{'query':'missing'})==[]
    assert not reports.can_finish()
    reports.call('read_report',{'id':'a'})
    assert reports.can_finish()
