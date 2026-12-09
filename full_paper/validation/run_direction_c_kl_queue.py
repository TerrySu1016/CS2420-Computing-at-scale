import json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
while True:
 p=ROOT/'validation/results/direction_c_cost.jsonl'
 rows=[json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
 if any(r['status']=='failed' for r in rows):raise RuntimeError('C cost control failure requires review')
 if sum(r['status']=='completed' for r in rows)==1:break
 time.sleep(15)
with (ROOT/'validation/logs/direction_c4/graph_kl1m.log').open('a',encoding='utf8') as f:
 subprocess.run([sys.executable,'-X','utf8','-u','validation/run_direction_c_kl.py','--mode','graph'],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
