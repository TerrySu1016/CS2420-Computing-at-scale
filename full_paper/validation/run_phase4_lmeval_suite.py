"""One-off serial GPU queue after the second-model suite completes."""
import json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];LOG=ROOT/'validation/logs/lmeval';LOG.mkdir(parents=True,exist_ok=True)
ledger=ROOT/'validation/results/opt350_phase4.jsonl'
print('Waiting for second-model suite; no GPU allocation yet.',flush=True)
while True:
    rows=list(map(json.loads,ledger.read_text().splitlines())) if ledger.exists() else []
    if any(x['status']=='failed' for x in rows):raise RuntimeError('Inspect second-model failure first')
    if len([x for x in rows if x['status']=='completed'])==7:break
    time.sleep(20)
assert (ROOT/'validation/lmeval_task_manifest.json').exists()
jobs=[('dense',1.)]+[(m,r) for r in [.875,.75] for m in ['cc_sensitive','graph_sensitive']]
for method,rho in jobs:
    name=f'{method}_{rho}';print('START',name,flush=True)
    with (LOG/(name+'.log')).open('a',encoding='utf8') as f:
        p=subprocess.run([str(ROOT/'.venv-lmeval/Scripts/python.exe'),'-X','utf8','-u','validation/run_lmeval.py','--recipe',method,'--rho',str(rho)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name)
    print('DONE',name,flush=True)
print('Full downstream suite complete.',flush=True)
