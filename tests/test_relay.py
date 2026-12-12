import io,json,urllib.error,pytest
from oncall.model import Model

@pytest.mark.parametrize('failure,expected',[(urllib.error.HTTPError('http://127.0.0.1',502,'temporary',{},None),{'status':502,'attempt':1}),(urllib.error.URLError('connection reset'),{'status':'network','attempt':1,'error_type':'URLError'})])
def test_relay_retries_transient_transport_errors(monkeypatch,tmp_path,failure,expected):
 token=tmp_path/'token';token.write_text('fixture');monkeypatch.setenv('ONCALL_RELAY_TOKEN_FILE',str(token))
 responses=iter([failure,io.BytesIO(json.dumps({'decision':{'action':'final','arguments':'{}','answer':'ok'},'usage':{'totalTokens':5},'model':'gpt-5.6-luna'}).encode())])
 def call(*args,**kwargs):
  result=next(responses)
  if isinstance(result,Exception):raise result
  return result
 monkeypatch.setattr('urllib.request.urlopen',call);monkeypatch.setattr('time.sleep',lambda _:None)
 m=Model('relay')
 try:
  result,usage=m.decide([],{});assert result['answer']=='ok' and usage['transport_retries']==[expected]
 finally:m.close()
