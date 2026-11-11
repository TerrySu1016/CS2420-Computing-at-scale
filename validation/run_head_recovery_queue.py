"""Finish stronger structural controls after the fixed teacher comparison."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    path=ROOT/'validation/results/teacher_recovery.jsonl'
    rows=list(map(json.loads,path.read_text().splitlines())) if path.exists() else []
    if any(r['status']=='failed' for r in rows):raise RuntimeError('Inspect teacher failure before continuing')
    if len([r for r in rows if r['status']=='completed'])==4:break
    time.sleep(15)
directory=ROOT/'validation/logs/head_recovery';directory.mkdir(exist_ok=True)
for name,args in [('initialize',['validation/run_head_ffn_baseline.py']),
                  ('freeze',['validation/prepare_head_recovery.py']),
                  ('recover',['validation/run_head_recovery.py','--mode','graph_heads','--objective','kl'])]:
    path=directory/(name+'.log')
    if path.exists():raise RuntimeError('Preserve existing log')
    print('START HEAD',name,flush=True)
    with path.open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect failed head stage '+name)
    print('DONE HEAD',name,flush=True)
