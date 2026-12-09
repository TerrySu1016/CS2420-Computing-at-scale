import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'validation/direction_d_fine_graph_launch.json'
assert not out.exists() and not (ROOT/'validation/results/direction_d.jsonl').exists()
names=['validation/run_direction_d_fine_graph.py','validation/DIRECTION_D_FINE_GRAPH_CONTROL.md',
       'ccpack/frontier.py','ccpack/moderate.py','ccpack/torch_methods.py','validation/run_phase3.py',
       'validation/run_phase4_curves.py','validation/run_opt.py','validation/prepare_phase3.py']
sources={}
for name in names:
    p=ROOT/name;h=hashlib.sha256(p.read_bytes()).hexdigest();sources[name]=h
    archive=ROOT/'validation/source_snapshots'/(h+p.suffix)
    if archive.exists():assert archive.read_bytes()==p.read_bytes()
    else:archive.write_bytes(p.read_bytes())
out.write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':sources,
                          'plans':[{'rho':rho,'seed':0} for rho in [.9,.92,.94]]},indent=2))
print('Fine-graph control frozen before D outcomes.')
