"""Freeze the common teacher engine and complete transformed SliceGPT assets."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

out=ROOT/'validation/slice_recovery_launch.json'
if out.exists():raise RuntimeError('Preserve sliced recovery launch')
teacher=json.loads((ROOT/'validation/teacher_recovery_launch.json').read_text())
rows=list(map(json.loads,(ROOT/'validation/results/slice_default_control.jsonl').read_text().splitlines()))
control=next(r for r in rows if r['dimension']==768 and r['status']=='completed');assert control['function_preservation_pass']
parent=next(r for r in rows if r['dimension']==512 and r['status']=='completed')
for p,sha in {**teacher['source_sha256'],**teacher['asset_sha256'],**parent['source_sha256']}.items():assert digest(ROOT/p)==sha,p
assert digest(ROOT/parent['endpoint_path'])==parent['endpoint_sha256']
files=['validation/SLICE_RECOVERY_PROTOCOL.md','validation/slice_endpoints.py','tests/test_slice_endpoints.py',
       'validation/run_slice_recovery.py','validation/prepare_slice_recovery.py','validation/run_slice_recovery_queue.py']
record={'created_utc':datetime.now(timezone.utc).isoformat(),'plans':[{'mode':'slice512','objective':'kl'}],
        'slice_parent':parent,'source_sha256':{**teacher['source_sha256'],**parent['source_sha256'],**snapshot([ROOT/p for p in files])},
        'asset_sha256':{**teacher['asset_sha256'],parent['endpoint_path']:parent['endpoint_sha256']},
        'input_token_budgets':teacher['input_token_budgets'],'confirmation_status':'reserved, unopened'}
out.write_text(json.dumps(record,indent=2)+'\n');print('FROZEN SLICE RECOVERY',digest(out),flush=True)
