"""Run or resume six graph-sliced controls, after the main GPU suite exits."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ledger=ROOT/'validation/results/phase3_graph_channel.jsonl'
for seed in range(3):
    for rho,width in [(.875,2496),(.75,1920)]:
        config={'recipe':'graph_channel','rho':rho,'dimension':width,'seed':seed}
        rows=[json.loads(l) for l in ledger.read_text().splitlines()] if ledger.exists() else []
        if any(r['config']==config and r['status']=='completed' for r in rows):continue
        name=f'graph_channel_rho{rho}_seed{seed}';print('START',name,flush=True)
        with (ROOT/'validation/logs/phase3'/(name+'.log')).open('a',encoding='utf-8') as f:
            subprocess.run([sys.executable,'-X','utf8','-u','validation/run_phase3_graph_channel.py','--seed',str(seed),'--rho',str(rho)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
        print('DONE',name,flush=True)
print('Completed six graph-sliced FFN controls.',flush=True)
