"""Run the two frozen context pilots only after the resource probe passes."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    path=ROOT/'validation/results/context_recovery_preflight.json'
    if path.exists():
        record=json.loads(path.read_text())
        if record['status']!='completed':raise RuntimeError('Inspect context resource failure')
        break
    time.sleep(20)
directory=ROOT/'validation/logs/context_recovery';directory.mkdir(exist_ok=True)
jobs=[('freeze',['validation/prepare_context_recovery.py'])]
jobs += [(f'cc_c{length}',['validation/run_context_recovery.py','--context',str(length)]) for length in [512,2048]]
jobs += [('summary',['validation/summarize_context_recovery.py'])]
for name,args in jobs:
    path=directory/(name+'.log')
    if path.exists():raise RuntimeError('Preserve context log')
    with path.open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect failed context stage '+name)
    print('CONTEXT STAGE DONE',name,flush=True)
