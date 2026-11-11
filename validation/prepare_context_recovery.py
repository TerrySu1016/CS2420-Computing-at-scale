"""Freeze the paired context pilot after its resource-only probe passes."""
import json,sys
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

destination=ROOT/'validation/context_recovery_launch.json'
if destination.exists():raise RuntimeError('Preserve launch')
probe_path=ROOT/'validation/results/context_recovery_preflight.json';probe=json.loads(probe_path.read_text())
assert probe['status']=='completed' and probe['updates']==8 and probe['no_quality_evaluation']
for p,sha in probe['source_sha256'].items():assert digest(ROOT/p)==sha,p
parent=json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
for p,sha in {**parent['source_sha256'],**parent['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
own=['validation/run_context_recovery.py','validation/prepare_context_recovery.py',
     'validation/context_recovery_ops.py','tests/test_context_recovery_ops.py',
     'validation/preflight_context_recovery.py','validation/CONTEXT_RECOVERY_PROTOCOL.md',
     'validation/prepare_context_recovery_data.py','validation/run_context_recovery_queue.py',
     'validation/summarize_context_recovery.py']
data_path=ROOT/'validation/context_recovery_data.json';data=json.loads(data_path.read_text())
assert probe['data_manifest_sha256']==digest(data_path)
source={**parent['source_sha256'],**snapshot([ROOT/p for p in own])}
assets={**parent['asset_sha256'],str(data_path.relative_to(ROOT)):digest(data_path),
        data['token_path']:digest(ROOT/data['token_path']),str(probe_path.relative_to(ROOT)):digest(probe_path)}
launch={**parent,'created_utc':datetime.now(timezone.utc).isoformat(),
    'plans':[{'mode':'cc','context':c,'objective':'kl'} for c in [512,2048]],
    'source_sha256':source,'asset_sha256':assets,'resource_probe_sha256':digest(probe_path),
    'study':'Matched text and prediction targets, context 512 versus 2048; pilot only',
    'confirmation_opened':False,'control_branch':'Earliest +10% quality-passing endpoint triggers equal-context graph/head/Slice controls.'}
destination.write_text(json.dumps(launch,indent=2)+'\n',encoding='utf8')
print('CONTEXT PILOT FROZEN',digest(destination),flush=True)
