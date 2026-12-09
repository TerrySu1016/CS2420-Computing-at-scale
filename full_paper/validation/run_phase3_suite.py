"""Resume the declared phase-3 matrix, sequentially on one local GPU."""
import json
from pathlib import Path
import subprocess,sys
ROOT=Path(__file__).resolve().parents[1];PY=sys.executable
LOG=ROOT/'validation/logs/phase3';LOG.mkdir(parents=True,exist_ok=True)
LEDGER=ROOT/'validation/results/phase3.jsonl'


def execute(name,args):
    print('START',name,flush=True)
    with (LOG/(name+'.log')).open('a',encoding='utf-8') as f:
        p=subprocess.run([PY,'-X','utf8','-u']+args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name)
    print('DONE',name,flush=True)


def run(recipe,seed,rho=1.,dimension=768):
    config={'recipe':recipe,'rho':rho,'dimension':dimension,'seed':seed}
    if LEDGER.exists():
        rows=[json.loads(l) for l in LEDGER.read_text().splitlines()]
        if any(r['config']==config and r['status']=='completed' for r in rows):return
    name=f'{recipe}_rho{rho}_dim{dimension}_seed{seed}'
    execute(name,['validation/run_phase3.py','--recipe',recipe,'--seed',str(seed),'--rho',str(rho),'--dimension',str(dimension)])


for seed in range(3):
    meta=ROOT/f'.cache/proposalc/phase3/cache_seed{seed}.json'
    if not meta.exists() or json.loads(meta.read_text()).get('status')!='completed':
        execute(f'cache_seed{seed}',['validation/prepare_phase3.py','--seed',str(seed)])
    if seed==0:run('dense',0)
    for rho in [.875,.75]:
        for recipe in ['uniform_channel','uniform_cc']:run(recipe,seed,rho)
    for width in [672,576,512]:run('slicegpt',seed,dimension=width)
    if not (ROOT/f'.cache/proposalc/phase3/sensitivity_seed{seed}.json').exists():
        execute(f'sensitivity_seed{seed}',['validation/run_phase3.py','--recipe','sensitivity','--seed',str(seed)])
    for rho in [.875,.75]:
        for recipe in ['tile_family_cc','tile_sensitive_cc']:run(recipe,seed,rho)
print('Completed all 34 declared model evaluations and three preparation/sensitivity sets.',flush=True)
