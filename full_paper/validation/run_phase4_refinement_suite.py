"""One-off serial refinement after the alpha development experiments."""
import json,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.provenance import snapshot
LOG=ROOT/'validation/logs/refinement';LOG.mkdir(parents=True,exist_ok=True)
ratios=[.89,.88,.84,5/6,.83,.82,.81]
manifest=ROOT/'validation/refinement_launch.json'
sources=snapshot([Path(__file__),ROOT/'validation/run_refined_curves.py',ROOT/'validation/run_phase4_curves.py',ROOT/'validation/REFINEMENT_PROTOCOL.md'])
if manifest.exists():assert json.loads(manifest.read_text())['source_sha256']==sources
else:manifest.write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':sources,'ratios':ratios,'seeds':[0,1,2],'methods':['graph_sensitive','cc_sensitive']},indent=2))
print('Waiting for alpha development suite; no GPU allocation yet.',flush=True)
while True:
    p=ROOT/'validation/results/alpha_ablation.jsonl';rr=list(map(json.loads,p.read_text().splitlines())) if p.exists() else []
    latest={json.dumps(r['config'],sort_keys=True):r['status'] for r in rr}
    if any(x=='failed' for x in latest.values()):raise RuntimeError('Inspect alpha failure before refinement')
    if len([r for r in rr if r['status']=='completed'])==6:break
    time.sleep(20)
for seed in [0,1,2]:
    for rho in ratios:
        for method in ['graph_sensitive','cc_sensitive']:
            name=f'{method}_seed{seed}_rho{rho}';print('START',name,flush=True)
            with (LOG/(name+'.log')).open('a',encoding='utf8') as f:
                p=subprocess.run([sys.executable,'-X','utf8','-u','validation/run_refined_curves.py','--recipe',method,'--rho',str(rho),'--seed',str(seed)],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
            if p.returncode:raise RuntimeError(f'Inspect {name}; child exit code={p.returncode}')
            print('DONE',name,flush=True)
for script in ['validation/summarize_refined_curves.py','validation/freeze_confirmation.py']:
    subprocess.run([sys.executable,'-X','utf8',script],cwd=ROOT,check=True)
print('Refinement complete and confirmation choices frozen.',flush=True)
