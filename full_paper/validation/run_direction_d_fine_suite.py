"""Continue the same GPU queue after the nine core D evaluations."""
import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
    p=ROOT/'validation/results/direction_d.jsonl'
    try:rows=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
    except json.JSONDecodeError:time.sleep(2);continue
    latest={json.dumps(r['config'],sort_keys=True):r for r in rows if r['config']['seed']==0}
    if any(r['status']=='failed' for r in latest.values()):raise RuntimeError('D needs failure review')
    if sum(r['status'] in ['completed','infeasible'] for r in latest.values())==9:break
    time.sleep(15)
time.sleep(3)
for rho in [.9,.92,.94]:
    print('START fine graph',rho,flush=True)
    with (ROOT/f'validation/logs/directions_cd/d_fine_{rho}.log').open('a',encoding='utf8') as f:
        subprocess.run([sys.executable,'-X','utf8','-u','validation/run_direction_d_fine_graph.py','--rho',str(rho)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    print('DONE fine graph',rho,flush=True)
