"""Freeze the one allowed adaptive stability extension before new scores."""
import json, sys
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out = ROOT/'validation/trajectory_extension_launch.json'
if out.exists():
    raise RuntimeError('Preserve frozen launch')
initial = ROOT/'validation/trajectory_screen_launch.json'
launch = json.loads(initial.read_text())
rows = [json.loads(s) for s in (ROOT/launch['ledger']).read_text().splitlines()]
assert len(rows) == 4 and all(r['status'] == 'completed' for r in rows)
parent = launch['parents']['opt125:0:0.75']
for r in rows:
    a = r['validation']['ppl']/parent['validation']['ppl']
    b = r['development_c4']['ppl']/parent['development_c4']['ppl']
    assert not (a < 1 and b < 1 and (a*b)**.5 <= .98)
sources = ['validation/TRAJECTORY_STABILITY_EXTENSION.md',
           'validation/run_trajectory_extension.py',
           'validation/prepare_trajectory_extension.py', 'ccpack/trajectory_ls.py',
           'tests/test_trajectory_ls.py', 'validation/run_opt.py', 'validation/run_g2.py']
launch.update(created_utc=datetime.now(timezone.utc).isoformat(),
              plans=[{'model':'opt125','seed':0,'rho':.75,'calibration_sequences':128,
                      'method':m} for m in ['teacher_dense_01', 'teacher_dense_10',
                                           'teacher_parent_01', 'teacher_parent_10']],
              ledger='validation/results/trajectory_extension.jsonl',
              development_extension=True, source_sha256=snapshot([ROOT/p for p in sources]))
launch['asset_sha256'].update({str(p.relative_to(ROOT)):digest(p) for p in
    [initial, ROOT/'validation/results/trajectory_screen.jsonl']})
out.write_text(json.dumps(launch,indent=2)+'\n')
print('FROZEN', digest(out))
