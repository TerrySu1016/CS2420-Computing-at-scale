"""Serialize the matched SliceGPT recovery after the head/control chain."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/opt350_offload_preflight.json'
    if p.exists() and json.loads(p.read_text())['status'] in ['completed','failed']:break
    time.sleep(15)
directory=ROOT/'validation/logs/slice_recovery';directory.mkdir(exist_ok=True)
for name,args in [('freeze',['validation/prepare_slice_recovery.py']),
                  ('recover',['validation/run_slice_recovery.py','--mode','slice512','--objective','kl'])]:
    path=directory/(name+'.log')
    if path.exists():raise RuntimeError('Preserve sliced recovery log')
    with path.open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect failed SliceGPT recovery stage '+name)
    print('SLICE RECOVERY DONE',name,flush=True)
