"""Freeze data, controls, code and decision rules for the unique-data study."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination = ROOT/'validation/diverse_recovery_launch.json'
if destination.exists(): raise RuntimeError('Preserve frozen launch')
data = json.loads((ROOT/'validation/diverse_recovery_data.json').read_text())
assert data['complete']
preflight = json.loads((ROOT/'validation/results/diverse_recovery_preflight.json').read_text())
assert preflight['passed'] and preflight['microbatch'] == 4
parent = json.loads((ROOT/'validation/cheap_recovery_launch.json').read_text())['parent']
controls = {}
for label, stem in [('graph_fine', 'direction_c_cost'), ('graph_kl', 'direction_c_kl')]:
    controls[label] = next(r for r in map(json.loads, (ROOT/f'validation/results/{stem}.jsonl').read_text().splitlines())
                           if r['status'] == 'completed')
    assert controls[label]['hardware']['tiles'] == 4008
sources = [ROOT/p for p in ['validation/DIVERSE_RECOVERY_PROTOCOL.md',
    'validation/prepare_diverse_recovery_data.py', 'validation/run_diverse_recovery.py',
    'validation/prepare_diverse_recovery.py', 'validation/preflight_diverse_recovery.py',
    'validation/run_diverse_recovery_queue.py',
    'validation/run_cheap_recovery.py', 'validation/run_trajectory_recovery.py',
    'validation/run_opt.py', 'validation/run_phase3.py', 'validation/run_phase4_curves.py',
    'validation/prepare_phase3.py', 'validation/run_compaction_followup.py',
    'validation/prepare_directions_data.py', 'tests/test_recovery_checkpoint_view.py']]
sources += sorted((ROOT/'ccpack').glob('*.py'))
assets = ['validation/diverse_recovery_data.json', 'validation/results/diverse_recovery_preflight.json',
          'validation/phase3_holdout.json', '.cache/proposalc/wikitext2/validation.parquet',
          'validation/results/direction_c_cost.jsonl', 'validation/results/direction_c_kl.jsonl',
          'validation/cheap_recovery_launch.json', parent['endpoint_path']]
assets += [v['token_path'] for v in data['groups'].values()]
hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text()); assets.append(hold['token_path'])
assets += [str(p.relative_to(ROOT)) for p in (ROOT/'.cache/proposalc/opt-125m').iterdir() if p.is_file()]
assets += [str(p.relative_to(ROOT)) for p in (ROOT/'.cache/proposalc/phase3').glob('*seed0*') if p.is_file()]
result = {'created_utc': datetime.now(timezone.utc).isoformat(),
          'plans': [{'mode': m} for m in ['cc', 'graph_fine', 'graph_kl']],
          'cc_parent': parent, 'graph_parents': controls,
          'input_token_budgets': [1048576, 4194304, 10485760],
          'source_sha256': snapshot(sources), 'asset_sha256': {p: digest(ROOT/p) for p in assets},
          'quality_gate': {'max_dense_ratio_each_dataset': 1.1, 'max_strong_control_gm_ratio': .98,
                           'must_beat_both_controls_each_dataset': True},
          'confirmation_status': 'reserved, unopened', 'preflight': preflight}
destination.write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
print('FROZEN UNIQUE RECOVERY', digest(destination), flush=True)
