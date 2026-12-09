"""One-off queue after development jobs, with immutable choices and new documents."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LOG=ROOT/'validation/logs/confirmation';LOG.mkdir(parents=True,exist_ok=True)
print('Waiting for refined development and frozen choices; no GPU allocation yet.',flush=True)
while True:
    p=ROOT/'validation/phase4_confirmation_choices.json'
    if p.exists():break
    time.sleep(20)
assert (ROOT/'validation/phase4_confirmation_choices.json').exists()
jobs=[('dense',['validation/run_confirmation.py','--recipe','dense','--seed','3'])]
for seed in [3,4]:
    jobs += [(f'cache{seed}',['validation/prepare_phase3.py','--seed',str(seed)]),
             (f'sensitivity{seed}',['validation/run_confirmation.py','--recipe','prepare','--seed',str(seed)])]
    jobs += [(f'{m}_seed{seed}',['validation/run_confirmation.py','--recipe',m,'--seed',str(seed)]) for m in ['cc_sensitive','graph_sensitive']]
for name,args in jobs:
    print('START',name,flush=True)
    with (LOG/(name+'.log')).open('a',encoding='utf8') as f:p=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name)
    print('DONE',name,flush=True)
print('Primary confirmation complete: dense plus four fresh-seed compressed models.',flush=True)
