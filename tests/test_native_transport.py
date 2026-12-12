import json,subprocess
from unittest.mock import Mock
from oncall.native import run_native

def test_launch_retry_keeps_same_job_id(monkeypatch):
    monkeypatch.setenv('ONCALL_SSH_HOST','test-host')
    monkeypatch.setattr('oncall.native.time.sleep',lambda _:None)
    calls=[]
    def execute(command,**kwargs):
        calls.append(command)
        if len(calls)==1:raise subprocess.TimeoutExpired(command,60)
        mode=command[-1].split()[-2]
        result={'launch':{'job_id':'ok'},'status':{'state':'done','exit_code':0},'result':{'oracle_pass':False}}[mode]
        return Mock(returncode=0,stdout=json.dumps(result),stderr='')
    monkeypatch.setattr('oncall.native.subprocess.run',execute)
    result=run_native({'task':{'id':'sre01'},'mode':'agent','trial':1})
    assert calls[0]==calls[1]
    assert len(calls)==4 and result['oracle_pass'] is False
    assert result['remote_job_id']==calls[0][-1].split()[-1]
