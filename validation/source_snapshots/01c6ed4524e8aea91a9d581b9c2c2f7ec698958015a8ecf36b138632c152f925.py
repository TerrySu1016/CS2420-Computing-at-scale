import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
source=['ccpack/cheap_selection.py','ccpack/group_sparsegpt.py','ccpack/dual_ls.py',
        'ccpack/moderate.py','validation/run_cheap_selection.py','validation/run_cheap_suite.py',
        'validation/run_phase3.py','validation/run_opt.py','validation/CHEAP_SELECTION_PROTOCOL.md',
        'validation/prepare_cheap_screen.py','tests/test_cheap_selection.py','tests/test_group_sparsegpt.py']
old=json.loads((ROOT/'validation/ls_selection_launch.json').read_text())
out=ROOT/'validation/cheap_screen_launch.json'
if out.exists():raise RuntimeError('Frozen launch already exists')
launch={'created_utc':datetime.now(timezone.utc).isoformat(),
    'plans':[{'method':m,'rho':.75,'seed':0} for m in ['score_ls','parallel_all','diagonal_obs','pair_basis','group_sparsegpt']],
    'allocations':old['allocations'],'source_sha256':snapshot([ROOT/p for p in source]),
    'asset_sha256':old['asset_sha256'],'ledger':'validation/results/cheap_screen.jsonl',
    'development_only':True,'pilot_ledgers':{p:digest(ROOT/p) for p in ['validation/results/cheap_selection_pilot.jsonl','validation/results/parallel_caps_pilot.jsonl']}}
out.write_text(json.dumps(launch,indent=2));print('FROZEN',digest(out))
