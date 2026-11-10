"""One-time, auditable routing-failure review and candidate-cache reuse."""
import ast,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out=ROOT/'validation/results/predecode_control_hw/a1_k1'
launch=ROOT/'validation/results/selection_physical_v3/launch.json'
record=json.loads((out/'record.json').read_text())
assert record['status']=='physical_failed'
assert '[ERROR GRT-0116]' in (out/'openroad.log').read_text()
assert not (ROOT/'validation/results/direction_d.jsonl').exists()
assert not (ROOT/'validation/directions_confirmation_launch.json').exists()
review={'created_utc':datetime.now(timezone.utc).isoformat(),
 'classification':'routing_infeasible_in_declared_flow','shape':[284,2216],
 'record_sha256':sha(out/'record.json'),'log_sha256':sha(out/'openroad.log'),
 'physical_launch_sha256':sha(launch),'no_imputed_area_or_timing':True}
(out/'failure_review.json').write_text(json.dumps(review,indent=2))
old=ROOT/'validation/direction_d_launch_v4.json';data=json.loads(old.read_text())
cache=ROOT/'.cache/proposalc/direction_d/candidates_seed0.json'
assert json.loads(cache.read_text())['complete']
# Verify numerical candidate construction itself is unchanged using its AST.
old_hash=next(h for n,h in data['source_sha256'].items() if n.replace('\\','/')=='validation/run_direction_d.py')
old_source=(ROOT/'validation/source_snapshots'/(old_hash+'.py')).read_text()
new_source=(ROOT/'validation/run_direction_d.py').read_text()
def node(source):
 n=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='make_candidates')
 # The cache-loading guard precedes model loading. Everything from model load on must match.
 index=next(i for i,x in enumerate(n.body) if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='model' for t in x.targets))
 return [ast.dump(x,include_attributes=False) for x in n.body[index:]]
assert node(old_source)==node(new_source)
data['created_utc']=review['created_utc']
data['supersedes_launch_sha256']=sha(old)
data['candidate_reuse']={'seed':0,'parent_launch_sha256':sha(old),'cache_sha256':sha(cache),'numerical_candidate_ast_identical':True}
data['execution_correction']='Exclude independently reviewed GRT-0116 routing failure; retain original failed record. D quality has not begun.'
for n in list(data['source_sha256']):data['source_sha256'][n]=sha(ROOT/n)
for n in ['validation/DIRECTION_D_ROUTING_FAILURE_ADDENDUM.md','validation/create_direction_d_v5.py']:
 data['source_sha256'][n]=sha(ROOT/n)
data['failure_review_sha256']=sha(out/'failure_review.json')
for n,h in data['source_sha256'].items():
 archive=ROOT/'validation/source_snapshots'/(h+Path(n).suffix)
 if not archive.exists():archive.write_bytes((ROOT/n).read_bytes())
target=ROOT/'validation/direction_d_launch_v5.json';assert not target.exists()
target.write_text(json.dumps(data,indent=2))
print(json.dumps({'v5_launch_sha256':sha(target),'candidate_reuse':data['candidate_reuse']}))
