import json
from oncall import sregym_driver as d

class Cluster:
    def __init__(self,*args):self.app={'namespace':'hotel','stages':['diagnosis','mitigation']};self.namespaces=['hotel'];self.stage='diagnosis';self.submissions=[]
    def http(self,*args):return {'stage':self.stage}
    def kubectl(self,*args):return {'stdout':'snapshot','returncode':0}
    def call(self,name,args):
        assert args['stage']==self.stage
        self.submissions.append({'stage':self.stage});self.stage='mitigation' if self.stage=='diagnosis' else 'done';return {'status':'200'}
class Model:
    def __init__(self,*args):pass
    def close(self):pass

def setup(monkeypatch,tmp_path,mode):
    monkeypatch.setenv('AGENT_LOGS_DIR',str(tmp_path));monkeypatch.setenv('KUBECONFIG','unused');monkeypatch.setenv('ONCALL_MODE',mode)
    monkeypatch.setattr(d,'SREGym',Cluster);monkeypatch.setattr(d,'Model',Model)

def test_budget_exhaustion_submits_for_grading(monkeypatch,tmp_path):
    setup(monkeypatch,tmp_path,'agent')
    class Agent:
        def __init__(self,*args):pass
        def run(self,*args):return {'completed':False,'trace':[],'answer':'','turns':60,'tokens':1000}
    monkeypatch.setattr(d,'Agent',Agent);d.main();r=json.loads((tmp_path/'oncall_result.json').read_text())
    assert r['budget_exhausted'] and not r['completed']
    assert [x['stage'] for x in r['submissions']]==['diagnosis','mitigation']
    assert 'oracle_pass' not in r

def test_invalid_baseline_plan_still_gets_official_grading(monkeypatch,tmp_path):
    setup(monkeypatch,tmp_path,'baseline')
    class Agent:
        def __init__(self,*args):pass
        def run(self,*args):return {'completed':True,'trace':[],'answer':'I cannot diagnose','turns':1,'tokens':100}
    monkeypatch.setattr(d,'Agent',Agent);d.main();r=json.loads((tmp_path/'oncall_result.json').read_text())
    assert r['plan_parse_failed'] and len(r['submissions'])==2

def test_wait_for_async_stage_transition(monkeypatch):
    from unittest.mock import Mock
    tools=Mock();tools.http.side_effect=[{'stage':'diagnosis'},{'stage':'diagnosis'},{'stage':'mitigation'}]
    sleep=Mock();monkeypatch.setattr(d.time,'sleep',sleep)
    d.wait_for_stage(tools,'mitigation')
    assert tools.http.call_count==3 and sleep.call_count==2
