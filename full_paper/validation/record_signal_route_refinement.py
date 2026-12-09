"""Retain the first incomplete physical execution before signal-only routing."""
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'validation/results/shared_selection_hw/a1_k1'
path=out/'record.json';r=json.loads(path.read_text())
assert r['status']=='logic_completed' and not (out/'physical_metrics.json').exists()
log=out/'openroad_allnets_cancelled.log'
event={'status':'cancelled_execution_refinement','recorded_utc':datetime.now(timezone.utc).isoformat(),
    'reason':'Make the already declared ideal-clock/no-CTS scope explicit in routing; apply the same signal-only flow to all eight cases before any completed physical result.',
    'partial_log_path':str(log.relative_to(ROOT)),'partial_log_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),
    'old_flow_sha256':hashlib.sha256((out.parent/'physical_flow.tcl').read_bytes()).hexdigest(),
    'completed_physical_measurement':False,'new_protocol':'hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md'}
assert not r.get('physical_execution_attempts')
r['physical_execution_attempts']=[event];path.write_text(json.dumps(r,indent=2))
print(json.dumps(event))
