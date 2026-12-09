import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'validation/results/shared_selection_hw/a1_k1'
path=out/'record.json';r=json.loads(path.read_text());assert r['status']=='physical_failed'
log=out/'openroad_tall_congested.log';assert '[ERROR GRT-0116]' in log.read_text()
event={'status':'failed_congestion','recorded_utc':datetime.now(timezone.utc).isoformat(),
       'error':r.pop('error'),'rectangle_um':[146,4424],'clock_ns':10,
       'record_path':str((out/'record_tall_congested.json').relative_to(ROOT)),
       'record_sha256':hashlib.sha256((out/'record_tall_congested.json').read_bytes()).hexdigest(),
       'log_path':str(log.relative_to(ROOT)),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest(),
       'scope':'No completed feasible area/timing result; dense direct-input routing failed.'}
r.setdefault('physical_execution_attempts',[]).append(event)
r['status']='logic_completed';path.write_text(json.dumps(r,indent=2));print(json.dumps(event))
