import hashlib,json,py_compile,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.run_direction_d import allocate
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
original=ROOT/'validation/run_direction_c_cost.py';prior=json.loads((ROOT/'validation/direction_c_cost_launch.json').read_text())
assert sha(original)==prior['source_sha256']['validation/run_direction_c_cost.py']
assert not (ROOT/'validation/directions_confirmation_launch.json').exists()
cache=ROOT/'.cache/proposalc/direction_d/candidates_seed0.json'
choice=allocate(json.loads(cache.read_text()),'graph',6366/7542,{0:1.})
assert choice['tiles']==6366 and choice['architecture_k']==0
code=original.read_text()
for before,after in {
 'direction_c_cost_launch.json':'direction_c_kl_launch.json',
 'results/direction_c_cost.jsonl':'results/direction_c_kl.jsonl',
 "CACHE/'directions_recovery_cost'":"CACHE/'directions_recovery_kl'",
 "sensitivity=graph_sensitivity(0,model,calib,meta,moments)\n    widths=graph_widths(4008,sensitivity['values']);assert graph_tiles(widths)==4008":"frozen=json.loads(LAUNCH.read_text())['literal_graph_choice']\n    widths=[c.get('width',3072) for c in frozen['choices']];assert graph_tiles(widths)==4008",
 "print('RECOVERY COST RESULT'":"print('RECOVERY KL RESULT'",
}.items():
 assert before in code,before
 code=code.replace(before,after)
target=ROOT/'validation/run_direction_c_kl.py';assert not target.exists()
target.write_text(code,encoding='utf8');py_compile.compile(str(target),doraise=True)
sources=dict(prior['source_sha256']);del sources['validation/run_direction_c_cost.py']
for name in ['validation/run_direction_c_kl.py','validation/create_c_kl_control.py','validation/DIRECTION_C_KL_CONTROL.md','validation/run_direction_d.py']:
 sources[name]=sha(ROOT/name)
for name,h in sources.items():
 assert sha(ROOT/name)==h,name
 archive=ROOT/'validation/source_snapshots'/(h+Path(name).suffix)
 if not archive.exists():archive.write_bytes((ROOT/name).read_bytes())
launch={**prior,'created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':sources,
 'literal_graph_choice':choice,'selection_candidate_cache_sha256':sha(cache),
 'purpose':'Same area-budget graph recovery, using actual whole-model KL candidate allocation instead of the quadratic sensitivity approximation.'}
(ROOT/'validation/direction_c_kl_launch.json').write_text(json.dumps(launch,indent=2))
print(json.dumps({'launch_sha256':sha(ROOT/'validation/direction_c_kl_launch.json'),'widths':[c.get('width',3072) for c in choice['choices']]}))
