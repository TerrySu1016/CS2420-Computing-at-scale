"""Freeze two uniform FFN-only allocations and exact provenance."""
import json, sys
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from ccpack.moderate import FAMILIES, matrix_shape, work_record

out = ROOT/'validation/ffn_redistribution_launch.json'
if out.exists():
    raise RuntimeError('Preserve launch')
parent_launch = json.loads((ROOT/'validation/trajectory_screen_launch.json').read_text())
counts = {}
for method, a, b in [('ffn_balanced',512,1792), ('ffn_input_heavy',384,2304)]:
    c = {f'{i}.{name}': (a if name=='fc1' else b if name=='fc2' else 768)
         for i in range(12) for name in FAMILIES}
    h = work_record(c, 'cc')
    assert h['tiles'] == 3888 and h['value_slot_ratio'] == .75
    counts[method] = c
sources = ['validation/FFN_REDISTRIBUTION_PROTOCOL.md',
           'validation/run_ffn_redistribution.py','validation/prepare_ffn_redistribution.py',
           'validation/run_cheap_selection.py', 'validation/run_phase3.py',
           'validation/run_opt.py', 'ccpack/conditional_packing.py',
           'ccpack/cheap_selection.py', 'ccpack/dual_ls.py', 'ccpack/moderate.py',
           'ccpack/torch_methods.py']
assets = dict(parent_launch['asset_sha256'])
cache = ROOT/'.cache/proposalc/phase3/cache_seed0.json'
meta = json.loads(cache.read_text())
for p in [cache, ROOT/meta['moment_path'], ROOT/'validation/trajectory_screen_launch.json']:
    assets[str(p.relative_to(ROOT))] = digest(p)
launch = {'created_utc':datetime.now(timezone.utc).isoformat(),
          'plans':[{'method':m, 'rho':.75, 'seed':0} for m in counts],
          'allocations':counts, 'ledger':'validation/results/ffn_redistribution.jsonl',
          'parent':parent_launch['parents']['opt125:0:0.75'],
          'source_sha256':snapshot([ROOT/p for p in sources]),'asset_sha256':assets,
          'selection':'Both PPLs improve and geometric mean <= 0.98 times parent; best mean log-PPL'}
out.write_text(json.dumps(launch,indent=2)+'\n')
print('FROZEN', digest(out))
