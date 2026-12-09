"""Freeze one equal-recovery combination and its historical comparators."""
import ast, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/cheap_recovery_launch.json'
if out.exists():raise RuntimeError('Preserve frozen launch')
parent=json.loads((ROOT/'validation/trajectory_screen_launch.json').read_text())['parents']['opt125:0:0.75']
comparators={}
for label,stem in [('old_cc','direction_c'),('graph_fine','direction_c_cost'),('graph_kl','direction_c_kl')]:
    rows=[json.loads(s) for s in (ROOT/f'validation/results/{stem}.jsonl').read_text().splitlines()]
    comparators[label]=next(r for r in rows if r['status']=='completed' and r['config']['mode']==('cc' if label=='old_cc' else 'graph'))
data=json.loads((ROOT/'validation/directions_data.json').read_text())['groups']['recovery']
for r in comparators.values():
    assert r['training_token_sha256']==data['token_sha256']
    assert r['optimizer_updates']==256 and r['skipped_updates']==0
    assert r['validation_sha256']==parent['validation_sha256'] and r['heldout_sha256']==parent['c4_sha256']
    assert digest(ROOT/r['endpoint_path'])==r['endpoint_sha256']
def loop_dump(path):
    tree=ast.parse(path.read_text())
    loop=next(n for n in ast.walk(tree) if isinstance(n,ast.For) and
              isinstance(n.target,ast.Name) and n.target.id=='step')
    return ast.dump(loop,include_attributes=False)
new_loop=loop_dump(ROOT/'validation/run_cheap_recovery.py')
assert all(loop_dump(ROOT/f'validation/{s}.py')==new_loop for s in
           ['run_direction_c','run_direction_c_cost','run_direction_c_kl'])
sources=['validation/CHEAP_RECOVERY_COMPOSITION_PROTOCOL.md','validation/run_cheap_recovery.py',
         'validation/prepare_cheap_recovery.py','validation/run_trajectory_recovery.py',
         'validation/run_direction_c.py','validation/run_direction_c_cost.py','validation/run_direction_c_kl.py',
         'validation/run_opt.py','validation/test_recovery_invariants.py']
assets=['validation/directions_data.json',data['token_path'],parent['endpoint_path'],
        'validation/phase3_holdout.json','validation/results/recovery_invariants.json',
        'validation/results/direction_c.jsonl','validation/results/direction_c_cost.jsonl',
        'validation/results/direction_c_kl.jsonl','validation/results/phase3.jsonl',
        '.cache/proposalc/opt-125m/pytorch_model.bin','.cache/proposalc/opt-125m/config.json']
launch={'created_utc':datetime.now(timezone.utc).isoformat(), 'plans':[{'mode':'cc'}],
        'parent':parent,'historical_comparators':comparators,'identical_training_loop_ast':True,
        'source_sha256':snapshot([ROOT/p for p in sources]),'asset_sha256':{p:digest(ROOT/p) for p in assets}}
out.write_text(json.dumps(launch,indent=2)+'\n'); print('FROZEN',digest(out))
