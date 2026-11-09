"""Run the frozen RIA recipe on new seeds, then test saved states and mechanisms."""
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];PY=sys.executable
main=ROOT/'validation/results/phase2_opt125m.jsonl'
saved=ROOT/'validation/results/phase2_saved.jsonl'


def execute(name,args):
    print('START',name,flush=True)
    with (ROOT/'validation/logs/phase2'/(name+'.log')).open('a',encoding='utf-8') as f:
        p=subprocess.run([PY,'-X','utf8','-u']+args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name)
    print('DONE',name,flush=True)


for seed in [1,2]:
    name=f'fc2_ria_seed{seed}'
    rows=[json.loads(l) for l in main.read_text().splitlines()]
    if any(r['config']['name']==name and r['status']=='completed' for r in rows):continue
    execute(name,['validation/run_phase2.py','--name',name,'--budget-json',json.dumps({'fc2':.5}),
                  '--grouping','ria_wanda','--compensation','exact_ls','--seed',str(seed),
                  '--save-weights',f'.cache/proposalc/phase2/{name}.pt'])

checks=[('fc2_ria','compensated','test'),('fc2_ria_seed1','compensated','test'),('fc2_ria_seed2','compensated','test'),
        ('fc2_ria','masked','validation'),('fc2_ria','local','validation'),('fc2_ria_affine','local','validation'),
        ('fc2_ria_mean','local','validation')]
for source,mode,split in checks:
    rows=[json.loads(l) for l in saved.read_text().splitlines()] if saved.exists() else []
    if any(r['status']=='completed' and r['config']=={'source_name':source,'mode':mode,'eval_split':split} for r in rows):continue
    execute(source+'_'+mode+'_'+split,['validation/run_phase2_saved.py','--source-name',source,'--mode',mode,'--eval-split',split])
