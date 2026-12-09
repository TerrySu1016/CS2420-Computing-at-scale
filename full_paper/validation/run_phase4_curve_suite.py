"""Sequential local-GPU development curves. All configurations remain in the ledger."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LOG=ROOT/'validation/logs/phase4';LOG.mkdir(parents=True,exist_ok=True)
for seed in [0,1,2]:
    jobs=[('graph_sensitivity',.875)]+[(method,rho) for rho in [.95,.9,.875,.85,.8,.75] for method in ['graph_sensitive','cc_fixed','cc_sensitive']]
    for method,rho in jobs:
        name=f'{method}_seed{seed}_rho{rho}'
        print('START',name,flush=True)
        with (LOG/(name+'.log')).open('a',encoding='utf8') as f:
            p=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_phase4_curves.py','--recipe',method,'--seed',str(seed),'--rho',str(rho)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
        if p.returncode:raise RuntimeError('Inspect '+name+'; child exit code='+str(p.returncode))
        print('DONE',name,flush=True)
print('Complete: 54 development curve points, including 12 explicit historical references.',flush=True)
