"""Freeze whole-model scoring before any D candidate or development outcome."""
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
old=ROOT/'validation/direction_d_launch_v2.json';out=ROOT/'validation/direction_d_launch_v3.json'
assert not out.exists()
assert not (ROOT/'validation/results/direction_d.jsonl').exists()
assert not (ROOT/'.cache/proposalc/direction_d/candidates_seed0.json').exists()
launch=json.loads(old.read_text());launch['supersedes_unexecuted_launch_sha256']=hashlib.sha256(old.read_bytes()).hexdigest()
launch['created_utc']=datetime.now(timezone.utc).isoformat()
launch['execution_correction']='Before D data: strengthen all pure and mixed candidates equally with measured one-layer whole-model KL on four calibration sequences; retain local NMSE diagnostically. Electrical/timing exclusion from v2 remains.'
launch['source_sha256']['validation/DIRECTION_D_SCORING_ADDENDUM.md']=''
for name in launch['source_sha256']:
    p=ROOT/name;h=hashlib.sha256(p.read_bytes()).hexdigest();launch['source_sha256'][name]=h
    archive=ROOT/'validation/source_snapshots'/(h+p.suffix)
    if archive.exists():assert archive.read_bytes()==p.read_bytes()
    else:archive.write_bytes(p.read_bytes())
out.write_text(json.dumps(launch,indent=2));print('D v3 whole-model scoring frozen before all D data.')
