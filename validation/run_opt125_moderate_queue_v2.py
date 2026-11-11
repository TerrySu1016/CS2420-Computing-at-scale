"""Run one fixed 125M budget after the complete 350M GPU family."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/opt350_batch_transfer.jsonl'
    if p.exists():
        try:rows=list(map(json.loads,p.read_text().splitlines()))
        except json.JSONDecodeError:rows=[]
        if any(r['status']=='failed' for r in rows):raise RuntimeError('Inspect transfer failure')
        if len(rows)==3 and all(r['status']=='completed' for r in rows):break
    time.sleep(20)
directory=ROOT/'validation/logs/opt125_moderate_batch_v2';directory.mkdir()
for seed in [0,1,2]:
    with (directory/f'seed{seed}.log').open('w',encoding='utf8') as stream:
        r=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_opt125_moderate_batch_v2.py',
            '--seed',str(seed)],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if r.returncode:raise RuntimeError('Inspect moderate transfer failure '+str(seed))
    print('MODERATE 125 SEED DONE',seed,flush=True)
