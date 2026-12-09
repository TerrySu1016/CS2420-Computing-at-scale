"""Serial scale screen starts after the complete A pilot releases the GPU."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/direction_a.jsonl'
    rows=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
    latest={json.dumps(r['config'],sort_keys=True):r for r in rows}
    if any(r['status']=='failed' for r in latest.values()):raise RuntimeError('A requires failure review')
    if sum(r['status']=='completed' for r in latest.values())==14:break
    time.sleep(15)
logs=ROOT/'validation/logs/direction_b';logs.mkdir(exist_ok=True)
launch=json.loads((ROOT/'validation/direction_b_launch.json').read_text())
for c in launch['plans']:
    key=f"{c['recipe']}_{c['rho']}";print('START B',key,flush=True)
    with (logs/(key+'.log')).open('a',encoding='utf8') as f:
        subprocess.run([sys.executable,'-X','utf8','-u','validation/run_direction_b.py','--recipe',c['recipe'],'--rho',str(c['rho'])],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    print('DONE B',key,flush=True)
