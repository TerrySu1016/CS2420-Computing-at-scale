"""One-off local queue; waits for the active curve suite before using the GPU."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LOG=ROOT/'validation/logs/phase4_opt350';LOG.mkdir(parents=True,exist_ok=True)
ledger=ROOT/'validation/results/phase4_curves.jsonl'
print('Waiting for 54 completed curve configurations; no GPU allocation yet.',flush=True)
while True:
    rr=list(map(json.loads,ledger.read_text().splitlines())) if ledger.exists() else []
    latest={json.dumps(r['config'],sort_keys=True):r['status'] for r in rr}
    if any(s=='failed' for s in latest.values()):raise RuntimeError('Unresolved curve failure requires inspection before continuing')
    if len([r for r in rr if r['status']=='completed'])==54:break
    time.sleep(20)
jobs=[('dual_gpu',['validation/check_dual_ls_gpu.py']),('dense350',['validation/run_opt350.py','--recipe','dense']),
      ('calibration350',['validation/prepare_opt350.py','--seed','0']),('sensitivity350',['validation/run_opt350.py','--recipe','sensitivity','--seed','0'])]
jobs += [(f'{method}_{rho}',['validation/run_opt350.py','--recipe',method,'--rho',str(rho),'--seed','0']) for rho in [.875,.75] for method in ['cc_fixed','cc_sensitive','graph_sensitive']]
for name,args in jobs:
    print('START',name,flush=True)
    with (LOG/(name+'.log')).open('a',encoding='utf8') as f:
        p=subprocess.run([sys.executable,'-X','utf8','-u',*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name+'; child exit code='+str(p.returncode))
    print('DONE',name,flush=True)
print('Second-model development suite complete: dense + six compressed points, seed 0.',flush=True)
