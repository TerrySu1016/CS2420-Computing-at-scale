"""One-shot serial GPU queue; no persistent automation."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
launch=json.loads((ROOT/'validation/direction_a_launch.json').read_text())
logs=ROOT/'validation/logs/direction_a';logs.mkdir(exist_ok=True)
for c in launch['plans']:
    key=f"{c['model']}_k{c['k']}_cluster{int(c['cluster'])}_s{c['seed']}"
    args=[sys.executable,'-X','utf8','-u','validation/run_direction_a.py','--model',c['model'],'--k',str(c['k']),'--seed',str(c['seed'])]
    if c['cluster']:args.append('--cluster')
    print('START',key,flush=True)
    log=logs/(key+'.log')
    with log.open('a',encoding='utf8') as f:subprocess.run(args,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    print('DONE',key,flush=True)
