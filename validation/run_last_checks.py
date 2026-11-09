"""Complete fair-compensation and seed checks after the existing GPU queue ends."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

import psutil

ROOT=Path(__file__).resolve().parents[1]
targets=[]
for process in psutil.process_iter(['pid','cmdline']):
    try:
        if any(str(a).replace('\\','/').endswith('validation/continue_validation.py')
               for a in (process.info['cmdline'] or [])):
            targets.append(process)
    except (psutil.NoSuchProcess,psutil.AccessDenied):pass
while targets:
    print('Waiting for the existing sequential GPU queue:',len(targets),'processes',flush=True)
    _,targets=psutil.wait_procs(targets,timeout=30)
vision=ROOT/'validation/results/vision_exploratory.jsonl'
if not vision.exists():raise RuntimeError('Earlier queue incomplete; inspect before continuing')
rows=[json.loads(line) for line in vision.read_text(encoding='utf-8').splitlines()]
protocol=json.loads((ROOT/'validation/vision_protocol.json').read_text())
if {(m,t) for m in protocol['models'] for t in protocol['methods']} - {(r['model'],r['method']) for r in rows if r['status']=='completed'}:
    raise RuntimeError('Vision queue incomplete; inspect failures first')
configs=[('ria_wanda','exact_ls',.5,0),('swap','obs',.875,1),('swap','obs',.875,2)]
logdir=ROOT/'validation/logs'/('last_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
logdir.mkdir(parents=True,exist_ok=False)
for group,comp,rho,seed in configs:
    ledger=ROOT/'validation/results/opt125m_g2_dev.jsonl'
    completed=[r['config'] for r in map(json.loads,ledger.read_text(encoding='utf-8').splitlines()) if r['status']=='completed']
    if any((c['grouping'],c['compensation'],c['rho'],c['seed'])==(group,comp,rho,seed) for c in completed):
        print('Already completed:',group,comp,rho,seed,flush=True);continue
    name=f'{group}_{comp}_{rho}_seed{seed}'
    print('Running',name,'log:',logdir/(name+'.log'),flush=True)
    with (logdir/(name+'.log')).open('w',encoding='utf-8') as log:
        result=subprocess.run([sys.executable,'-X','utf8','-u',str(ROOT/'validation/run_g2.py'),
                               '--grouping',group,'--compensation',comp,'--rho',str(rho),'--seed',str(seed)],
                              cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:raise SystemExit(result.returncode)
    print('Completed',name,flush=True)
