"""One-off alpha quality sweep after downstream evaluation releases the GPU."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LOG=ROOT/'validation/logs/alpha';LOG.mkdir(parents=True,exist_ok=True)
expected=[('dense',1.)]+[(m,r) for r in [.875,.75] for m in ['cc_sensitive','graph_sensitive']]
print('Waiting for downstream evaluation; no GPU allocation yet.',flush=True)
while True:
    paths=[ROOT/f'validation/results/lmeval/{m}_rho{r}_seed0.json' for m,r in expected]
    if all(p.exists() and json.loads(p.read_text())['status']=='completed' for p in paths):break
    time.sleep(20)
for rho in [.875,.75]:
    for alpha in [2,4,8]:
        name=f'a{alpha}_rho{rho}';print('START',name,flush=True)
        with (LOG/(name+'.log')).open('a',encoding='utf8') as f:
            p=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_alpha_ablation.py','--alpha',str(alpha),'--rho',str(rho)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        if p.returncode:raise RuntimeError('Inspect '+name)
        print('DONE',name,flush=True)
print('Alpha development sweep complete.',flush=True)
