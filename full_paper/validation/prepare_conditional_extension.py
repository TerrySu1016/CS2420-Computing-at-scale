import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.provenance import snapshot
from validation.prepare_phase3 import digest
out=ROOT/'validation/conditional_extension_launch.json'
if out.exists():raise RuntimeError('Preserve launch')
launch=json.loads((ROOT/'validation/cheap_screen_launch.json').read_text())
launch.update(created_utc=datetime.now(timezone.utc).isoformat(),plans=[{'method':m,'rho':.75,'seed':0} for m in ['conditional_groups','obs_parallel']],
    ledger='validation/results/conditional_extension.jsonl',adaptive_development=True)
launch['source_sha256'].update(snapshot([ROOT/p for p in ['ccpack/conditional_packing.py','validation/run_conditional_packing.py',
    'validation/CONDITIONAL_PACKING_EXTENSION.md','validation/prepare_conditional_extension.py','tests/test_conditional_packing.py']]))
out.write_text(json.dumps(launch,indent=2));print('EXTENSION FROZEN',digest(out),flush=True)
