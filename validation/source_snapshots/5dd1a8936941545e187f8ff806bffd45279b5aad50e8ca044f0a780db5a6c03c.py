"""Freeze exact head baseline assets and the common recovery engine."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination=ROOT/'validation/head_recovery_launch.json'
if destination.exists():raise RuntimeError('Preserve head recovery launch')
old=json.loads((ROOT/'validation/teacher_recovery_launch.json').read_text())
parent=json.loads((ROOT/'validation/results/head_ffn_baseline.json').read_text())
assert parent['status']=='completed'
for path,sha in {**old['source_sha256'],**old['asset_sha256'],**parent['source_sha256']}.items():
    assert digest(ROOT/path)==sha,path
assert digest(ROOT/parent['endpoint_path'])==parent['endpoint_sha256']
files=['validation/HEAD_RECOVERY_PROTOCOL.md','validation/run_head_recovery.py',
       'validation/prepare_head_recovery.py','validation/recovery_endpoints.py',
       'tests/test_recovery_endpoints.py','validation/run_head_recovery_queue.py']
source={**old['source_sha256'],**parent['source_sha256'],**snapshot([ROOT/p for p in files])}
assets={**old['asset_sha256'],parent['endpoint_path']:parent['endpoint_sha256'],
        'validation/results/head_ffn_baseline.json':digest(ROOT/'validation/results/head_ffn_baseline.json')}
record={'created_utc':datetime.now(timezone.utc).isoformat(),
        'plans':[{'mode':'graph_heads','objective':'kl'}],'head_parent':parent,
        'source_sha256':source,'asset_sha256':assets,'quality_gate':old['quality_gate'],
        'input_token_budgets':old['input_token_budgets'],'confirmation_status':'reserved, unopened'}
destination.write_text(json.dumps(record,indent=2)+'\n')
print('FROZEN HEAD RECOVERY',digest(destination),flush=True)
