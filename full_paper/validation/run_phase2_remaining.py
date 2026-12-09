"""Finish the prespecified confirmation, strong baseline and vision controls."""
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];PY=sys.executable
logs=ROOT/'validation/logs/phase2'

def run(name,args):
    print('START',name,flush=True)
    with (logs/(name+'.log')).open('a',encoding='utf-8') as log:
        p=subprocess.run([PY,'-X','utf8','-u']+args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Inspect '+name)
    print('DONE',name,flush=True)

run('confirmation_driver',['validation/run_phase2_confirmation.py'])
for seed,split in [(1,'validation'),(2,'validation'),(0,'test'),(1,'test'),(2,'test')]:
    rows=[json.loads(l) for l in (ROOT/'validation/results/phase2_channel.jsonl').read_text().splitlines()]
    if any(r['status']=='completed' and r['config']=={'seed':seed,'eval_split':split} for r in rows):continue
    run(f'channel_seed{seed}_{split}',['validation/run_phase2_channel.py','--seed',str(seed),'--eval-split',split])
run('vision_driver',['validation/run_phase2_vision.py'])
