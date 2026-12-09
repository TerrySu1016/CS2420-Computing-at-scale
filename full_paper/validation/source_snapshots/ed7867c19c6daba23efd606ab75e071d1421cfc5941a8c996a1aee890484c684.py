"""Audit the transfer, then run every fixed stronger structural baseline."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/opt350_cheap_transfer.jsonl'
    if p.exists():
        raw=list(map(json.loads,p.read_text().splitlines()))
        if any(r['status']=='failed' for r in raw):raise RuntimeError('Inspect transfer failure')
        if sum(r['status']=='completed' for r in raw)==3:break
    time.sleep(20)
directory=ROOT/'validation/logs/opt350_head_ffn';directory.mkdir()
jobs=[('transfer_audit',['validation/summarize_opt350_cheap_transfer.py'])]
jobs += [(f'seed{seed}',['validation/run_opt350_head_ffn.py','--seed',str(seed)]) for seed in [0,1,2]]
for name,args in jobs:
    with (directory/f'{name}.log').open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect second-model control stage '+name)
    print('OPT350 CONTROL STAGE DONE',name,flush=True)
