"""Retain the explicitly cancelled generic calibration, not a quality failure."""
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ledger=ROOT/'validation/results/direction_b.jsonl'
assert not ledger.exists()
launch=ROOT/'validation/direction_b_launch_v2.json';old=json.loads(launch.read_text())
log=ROOT/'validation/logs/direction_b/prepare_1.0.log'
preserved=ROOT/'validation/logs/direction_b/prepare_generic_cancelled.log'
assert not preserved.exists();preserved.write_bytes(log.read_bytes())
record={'config':{'recipe':'prepare','rho':1.0},'status':'cancelled_execution_change',
        'finished_utc':datetime.now(timezone.utc).isoformat(),'launch_sha256':hashlib.sha256(launch.read_bytes()).hexdigest(),
        'source_sha256':old['source_sha256'],'log_path':str(preserved.relative_to(ROOT)),
        'log_sha256':hashlib.sha256(preserved.read_bytes()).hexdigest(),
        'partial_cache':'.cache/proposalc/directions_opt13/seed0',
        'reason':'Deliberately stopped the verified generic calibration child after validating batched alpha=2 scoring. No model-quality result existed. All 24 layers will be recalibrated in a separate cache.',
        'native_exit_code':4294967295,'quality_failure':False}
ledger.write_text(json.dumps(record)+'\n');print('Retained cancelled execution and original log.')
