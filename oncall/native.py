import json,os,subprocess,time,uuid,hashlib
from pathlib import Path

REMOTE='/mnt/ssd/watchdesk'
def run_native(request):
    remote=os.getenv('ONCALL_REMOTE_ROOT',REMOTE)
    if not remote.startswith('/mnt/ssd/') or any(c not in '/-_.abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789' for c in remote):raise ValueError('Invalid remote experiment path')
    host=os.environ.get('ONCALL_SSH_HOST')
    if not host:raise RuntimeError('Set ONCALL_SSH_HOST to the prepared CloudLab host; native tasks require a reset environment.')
    options=['-C','-o','BatchMode=yes','-o','ConnectTimeout=15']
    if address:=os.getenv('ONCALL_SSH_ADDRESS'):
        options += ['-o','HostName='+address,'-o','HostKeyAlias='+host.rsplit('@',1)[-1]]
    job=uuid.uuid4().hex
    if directory:=os.getenv('ONCALL_NATIVE_JOBS_DIR'):
        folder=Path(directory);folder.mkdir(parents=True,exist_ok=True)
        key=hashlib.sha256(json.dumps([host,request],sort_keys=True).encode()).hexdigest()
        record=folder/(key+'.json')
        if record.exists():job=json.loads(record.read_text())['job_id']
        else:record.write_text(json.dumps({'job_id':job,'host':host,'request':request},indent=2))
    def call(mode,payload=None):
        # Every launch retry uses the same idempotency key; never duplicate a trial.
        for attempt in range(20):
            try:
                proc=subprocess.run(['ssh',*options,host,f'{remote}/SREGym/.venv/bin/python {remote}/remote_job.py {mode} {job}'],input=json.dumps(payload) if payload is not None else '',text=True,capture_output=True,timeout=60)
                if proc.returncode==255:
                    if attempt<19:time.sleep(5);continue
                    raise RuntimeError(f'SSH connection failed; remote job {job} may still be running: '+proc.stderr[-2000:])
                if proc.returncode:raise RuntimeError(proc.stderr[-4000:])
                return json.loads(proc.stdout)
            except (subprocess.TimeoutExpired,json.JSONDecodeError):
                if attempt==19:raise
                time.sleep(2)
    call('launch',request);start=time.monotonic()
    while time.monotonic()-start<7200:
        state=call('status')
        if state['state']=='done':
            if state['exit_code']:raise RuntimeError(f'Remote attempt failed; inspect {host}:{remote}/jobs/{job}/error.txt')
            result=call('result');result['remote_job_id']=job;return result
        time.sleep(15)
    raise TimeoutError(f'Remote attempt exceeded two hours; inspect {host}:{remote}/jobs/{job} before any retry')
