"""Freeze the bounded teacher objective/control experiment after resource test."""
import json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

path=ROOT/'validation/teacher_recovery_launch.json'
if path.exists():raise RuntimeError('Preserve frozen launch')
old=json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
preflight=json.loads((ROOT/'validation/results/teacher_recovery_preflight.json').read_text())
assert preflight['status']=='completed' and preflight['no_quality_evaluation']
sources=['validation/TEACHER_RECOVERY_PROTOCOL.md','validation/run_teacher_recovery.py',
         'validation/prepare_teacher_recovery.py','validation/teacher_recovery_ops.py',
         'tests/test_teacher_recovery.py','validation/run_teacher_recovery_queue.py']
source_sha={**old['source_sha256'],**snapshot([ROOT/p for p in sources])}
assets={**old['asset_sha256'],'validation/results/teacher_recovery_preflight.json':digest(ROOT/'validation/results/teacher_recovery_preflight.json')}
record={'created_utc':datetime.now(timezone.utc).isoformat(),
        'plans':[{'mode':m,'objective':'kl'} for m in ['cc','graph_fine','graph_kl']]+[{'mode':'cc','objective':'ce'}],
        'cc_parent':old['cc_parent'],'graph_parents':old['graph_parents'],
        'source_sha256':source_sha,'asset_sha256':assets,'quality_gate':old['quality_gate'],
        'input_token_budgets':[1048576,4194304], 'confirmation_status':'reserved, unopened'}
path.write_text(json.dumps(record,indent=2)+'\n');print('FROZEN TEACHER RECOVERY',digest(path),flush=True)
