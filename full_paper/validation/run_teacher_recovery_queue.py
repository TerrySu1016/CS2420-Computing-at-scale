"""Wait for existing GPU jobs, then run the fixed teacher-recovery comparison."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/slice_default_control.jsonl'
    rows=list(map(json.loads,p.read_text().splitlines())) if p.exists() else []
    if any(r['status']=='failed' for r in rows):raise RuntimeError('Inspect SliceGPT failure before continuing GPU queue')
    if len([r for r in rows if r['status']=='completed'])==2:break
    time.sleep(15)
directory=ROOT/'validation/logs/teacher_recovery';directory.mkdir(exist_ok=True)
jobs=[('preflight',['validation/run_teacher_recovery.py','--mode','cc','--objective','kl','--preflight']),
      ('freeze',['validation/prepare_teacher_recovery.py'])]
jobs += [(mode+'_'+objective,['validation/run_teacher_recovery.py','--mode',mode,'--objective',objective])
         for mode,objective in [('cc','kl'),('graph_fine','kl'),('graph_kl','kl'),('cc','ce')]]
for name,args in jobs:
    path=directory/(name+'.log')
    if path.exists():raise RuntimeError('Preserve existing log')
    print('START',name,flush=True)
    with path.open('w',encoding='utf8') as f:
        result=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect failed '+name)
    print('DONE',name,flush=True)
print('ALL TEACHER-RECOVERY ARMS COMPLETE',flush=True)
