"""Follow the main local queue without competing for its GPU."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
out=ROOT/'validation/results/lc_20261201'
while True:
    d=json.loads((out/'campaign.json').read_text())
    if d['status']!='running':break
    time.sleep(15)
for seed in (0,1,2):
    with (out/f'fixed_seed{seed}.log').open('w') as f:
        result=subprocess.run([sys.executable,'-u',str(Path(__file__).with_name('run.py')),
                               '--model','125m','--seed',str(seed),'--rho','.75','--points','1','--output',str(out)],
                              cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=1800)
    if result.returncode:raise RuntimeError(f'Fixed-slope ablation seed {seed} failed')
