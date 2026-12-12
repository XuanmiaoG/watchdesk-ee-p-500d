import json,shlex,os
from pathlib import Path
root=Path(__file__).resolve().parent;app=root/'oncall_eval';python=root/'SREGym/.venv/bin/python'
entries=[]
for name,mode in [('oncall','agent'),('oncall_baseline','baseline')]:
 entries.append({'name':name,'kickoff_command':shlex.join([str(python),'-m','oncall.sregym_driver']),'kickoff_workdir':str(app),'kickoff_env':{'API_HOSTNAME':'127.0.0.1','API_PORT':os.getenv('API_PORT','8000'),'ONCALL_BACKEND':'relay','ONCALL_MODE':mode,'ONCALL_RELAY_TOKEN_FILE':str(app/'.runtime/relay.token'),'ONCALL_RELAY_URL':'http://127.0.0.1:18761'},'container_isolation':False,'install_script':None})
# JSON is valid YAML; no extra dependency required.
(root/'agents.json').write_text(json.dumps({'agents':entries},indent=2))
