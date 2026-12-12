from unittest.mock import Mock
import run_qa

def test_budget_failure_keeps_measured_trace(monkeypatch):
    model=Mock()
    trace=[{'kind':'model','output':{'action':'final','answer':'UNKNOWN'}}]
    result={'answer':'','completed':False,'trace':trace,'turns':8,'tokens':123,'model':'gpt-5.6-luna','backend':'relay'}
    monkeypatch.setattr(run_qa,'Model',Mock(return_value=model))
    monkeypatch.setattr(run_qa,'Agent',Mock(return_value=Mock(run=Mock(return_value=result))))
    task={'id':'x','report':'release r42','question':'Which release?','answer_format':'short','expected':'r42'}
    row=run_qa.trial(task,'agent',1)
    assert row['status']=='completed' and row['passed'] is False
    assert row['trace']==trace and row['tokens']==123 and row['turns']==8
    model.close.assert_called_once()
