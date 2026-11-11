"""Freeze the declared initial trajectory screen before observing results."""
import json, sys
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out = ROOT/'validation/trajectory_screen_launch.json'
if out.exists():
    raise RuntimeError('Preserve frozen launch')
rows = [json.loads(s) for s in (ROOT/'validation/results/conditional_extension.jsonl').read_text().splitlines()]
parent = next(r for r in rows if r['config'] == {'method':'obs_parallel','rho':.75,'seed':0} and r['status']=='completed')
assert digest(ROOT/parent['endpoint_path']) == parent['endpoint_sha256']
sources = ['validation/TRAJECTORY_RECOVERY_PROTOCOL.md','ccpack/trajectory_ls.py',
           'tests/test_trajectory_ls.py','validation/run_trajectory_recovery.py',
           'validation/prepare_trajectory_screen.py','validation/run_opt.py','validation/run_g2.py']
asset_names = ['validation/results/conditional_extension.jsonl','validation/phase3_holdout.json',
               'validation/assets_manifest.json','.cache/proposalc/opt-125m/config.json',
               '.cache/proposalc/opt-125m/pytorch_model.bin',
               '.cache/proposalc/tokens/c4_seed0_n128_t2048.pt',
               '.cache/proposalc/tokens/c4_seed0_n128_t2048.json',parent['endpoint_path']]
launch = {'created_utc':datetime.now(timezone.utc).isoformat(),
          'plans':[{'model':'opt125','seed':0,'rho':.75,'calibration_sequences':32,'method':m}
                   for m in ['mean','dense_affine','propagated_local','teacher_block']],
          'ledger':'validation/results/trajectory_screen.jsonl',
          'parents':{'opt125:0:0.75':parent},
          'source_sha256':snapshot([ROOT/p for p in sources]),
          'asset_sha256':{p:digest(ROOT/p) for p in asset_names},
          'selection':'Improve both development datasets and geometric mean PPL by >=2%; best mean log-PPL, time breaks ties'}
out.write_text(json.dumps(launch,indent=2)+'\n')
print('FROZEN',digest(out))
