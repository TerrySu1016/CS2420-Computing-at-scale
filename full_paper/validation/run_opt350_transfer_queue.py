"""Serialize three no-gradient transfer runs after the context branch closes."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/context_control_branch.json'
    if p.exists() and json.loads(p.read_text())['status'] in ['not_triggered','completed']:break
    time.sleep(20)
directory=ROOT/'validation/logs/opt350_cheap_transfer';directory.mkdir()
for seed in [0,1,2]:
    with (directory/f'seed{seed}.log').open('w',encoding='utf8') as stream:
        result=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_opt350_cheap_transfer.py','--seed',str(seed)],
            cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect failed transfer seed '+str(seed))
    print('TRANSFER SEED COMPLETE',seed,flush=True)
