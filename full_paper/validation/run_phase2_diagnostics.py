"""Execute only the six prespecified operator-family interventions, sequentially."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
logs=ROOT/'validation/logs/phase2';logs.mkdir(parents=True,exist_ok=True)
ledger=ROOT/'validation/results/phase2_opt125m.jsonl'
for family in ['fc1','fc2','self_attn.q_proj','self_attn.k_proj','self_attn.v_proj','self_attn.out_proj']:
    name='diagnostic_'+family
    done=[json.loads(l) for l in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']['name']==name and r['status']=='completed' for r in done):
        print('Completed record exists, skipping',name,flush=True);continue
    log=logs/(name+'.log')
    print('START',name,flush=True)
    with log.open('a',encoding='utf-8') as f:
        result=subprocess.run([sys.executable,'-X','utf8','-u',str(ROOT/'validation/run_phase2.py'),
                               '--name',name,'--budget-json',json.dumps({family:.5})],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect '+str(log))
    r=json.loads(ledger.read_text().splitlines()[-1])
    print('DONE',name,'PPL',r['ppl'],'tiles',r['hardware']['ideal_tile_speedup'],flush=True)
