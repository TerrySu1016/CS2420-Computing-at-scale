import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
PY=sys.executable
jobs=[
 ('fc2_ria_mean',[PY,'-X','utf8','-u','validation/run_phase2_affine.py','--name','fc2_ria_mean','--source-name','fc2_ria','--mode','mean_bias_only']),
 ('fc2_ria_affine',[PY,'-X','utf8','-u','validation/run_phase2_affine.py','--name','fc2_ria_affine','--source-name','fc2_ria','--mode','affine_ls']),
 ('uniform_fixed_matched_tiles',[PY,'-X','utf8','-u','validation/run_phase2.py','--name','uniform_fixed_matched_tiles','--budget-json',json.dumps({n:5/6 for n in ['fc1','fc2','self_attn.q_proj','self_attn.k_proj','self_attn.v_proj','self_attn.out_proj']}),'--grouping','fixed','--compensation','exact_ls'])]
for name,args in jobs:
    rows=[json.loads(l) for l in (ROOT/'validation/results/phase2_opt125m.jsonl').read_text().splitlines()]
    if any(r['config']['name']==name and r['status']=='completed' for r in rows):continue
    print('START',name,flush=True)
    with (ROOT/'validation/logs/phase2'/(name+'.log')).open('a',encoding='utf-8') as log:
        result=subprocess.run(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:raise RuntimeError('Inspect log: '+name)
    row=json.loads((ROOT/'validation/results/phase2_opt125m.jsonl').read_text().splitlines()[-1])
    print('DONE',name,'PPL',row['ppl'],flush=True)
