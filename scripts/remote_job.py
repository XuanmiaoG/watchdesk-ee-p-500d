"""Detach a single benchmark attempt from SSH and persist its exit status."""
import json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;JOBS=ROOT/'jobs'
mode,job_id=sys.argv[1:3]
if not re.fullmatch(r'[0-9a-f]{32}',job_id):raise ValueError('Invalid job ID')
folder=JOBS/job_id
if mode=='launch':
 request=json.load(sys.stdin);JOBS.mkdir(exist_ok=True)
 try:folder.mkdir(mode=0o700)
 except FileExistsError:
  if json.loads((folder/'request.json').read_text())!=request:raise ValueError('Job ID reused with different request')
 else:
  (folder/'request.json').write_text(json.dumps(request))
  subprocess.Popen([sys.executable,__file__,'worker',job_id],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
 print(json.dumps({'job_id':job_id}))
elif mode=='worker':
 with (folder/'request.json').open() as request,(folder/'result.json').open('w') as output,(folder/'error.txt').open('w') as error:
  proc=subprocess.run([sys.executable,str(ROOT/'native_once.py')],stdin=request,stdout=output,stderr=error,start_new_session=True)
 (folder/'exit.tmp').write_text(str(proc.returncode));os.replace(folder/'exit.tmp',folder/'exit')
elif mode=='status':
 if not folder.is_dir():raise FileNotFoundError('Remote job has not been launched')
 print(json.dumps({'state':'done','exit_code':int((folder/'exit').read_text())} if (folder/'exit').exists() else {'state':'pending'}))
elif mode=='result':
 if not (folder/'exit').exists():raise RuntimeError('Job still running')
 if int((folder/'exit').read_text()):raise RuntimeError((folder/'error.txt').read_text()[-4000:])
 print((folder/'result.json').read_text())
else:raise ValueError('Unknown mode')
