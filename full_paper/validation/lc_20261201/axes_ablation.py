"""Complete the stronger axis-selection control after the local task queue."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201'
while len([p for p in (OUT/'downstream').glob('opt*.json') if json.loads(p.read_text())['status']=='completed'])<8:
    if any(json.loads(p.read_text())['status']=='failed' for p in (OUT/'downstream').glob('opt*.json')):raise RuntimeError('Prior task queue failed')
    time.sleep(10)
for model in ('125m','350m'):
    for seed in (0,1,2):
        cmd=[sys.executable,'-u','validation/lc_20261201/run.py','--model',model,'--seed',str(seed),'--rho','.75',
             '--method','cc_axis','--batch-rows','8','--output',str(OUT)]
        if model=='350m':cmd+=['--fresh-moments']
        with (OUT/f'axis_{model}_s{seed}.log').open('w') as f:
            subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=2400)
