"""Locked fc2 scope comparison, launched only after the family diagnostics."""
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
protocol=json.loads((ROOT/'validation/phase2_fc2_followup.json').read_text())
ledger=ROOT/'validation/results/phase2_opt125m.jsonl'
logs=ROOT/'validation/logs/phase2'
for config in protocol['new_runs']:
    done=[json.loads(l) for l in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']['name']==config['name'] and r['status']=='completed' for r in done):continue
    args=[sys.executable,'-X','utf8','-u',str(ROOT/'validation/run_phase2.py'),
          '--name',config['name'],'--budget-json',json.dumps(protocol['locked_budget']),
          '--grouping',config['grouping'],'--compensation',config['compensation'],'--seed',str(config['seed']),
          '--save-weights',f'.cache/proposalc/phase2/{config["name"]}_seed0.pt']
    print('START',config['name'],flush=True)
    with (logs/(config['name']+'.log')).open('a',encoding='utf-8') as f:
        process=subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if process.returncode:raise RuntimeError('Inspect log for '+config['name'])
    result=json.loads(ledger.read_text().splitlines()[-1])
    print('DONE',config['name'],'PPL',result['ppl'],flush=True)
