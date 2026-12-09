"""Finish the already requested local validation, keeping GPU jobs sequential."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

import psutil

root=Path(__file__).resolve().parents[1]
targets=[]
for process in psutil.process_iter(['pid','cmdline']):
    try:
        command=process.info['cmdline'] or []
        if command and any(str(a).replace('\\','/').endswith('validation/run_development.py') for a in command):
            targets.append(process)
    except (psutil.NoSuchProcess,psutil.AccessDenied): pass
while targets:
    print('Waiting for the existing G2 GPU run; active processes:',len(targets),flush=True)
    _,targets=psutil.wait_procs(targets,timeout=30)
rows=[json.loads(line) for line in (root/'validation/results/opt125m_g2_dev.jsonl').read_text().splitlines()]
completed={(r['config']['grouping'],r['config']['compensation']) for r in rows if r['status']=='completed'}
expected={(x['grouping'],x['compensation']) for x in json.loads((root/'validation/g2_protocol.json').read_text())['configurations']}
if not expected<=completed: raise RuntimeError('Initial G2 set is incomplete; inspect failures before follow-ups')
print('Starting exact-LS, light-budget and SliceGPT follow-ups',flush=True)
result=subprocess.run([sys.executable,'-X','utf8','-u',str(root/'validation/run_followup.py')],cwd=root)
if result.returncode: raise SystemExit(result.returncode)
log=root/'validation/logs'/('vision_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.log')
print('Starting public-data vision exploration; log:',log,flush=True)
with log.open('w',encoding='utf-8') as output:
    result=subprocess.run([sys.executable,'-X','utf8','-u',str(root/'validation/run_vision.py')],
                          cwd=root,stdout=output,stderr=subprocess.STDOUT)
print('Remaining validation exit code:',result.returncode,flush=True)
raise SystemExit(result.returncode)
