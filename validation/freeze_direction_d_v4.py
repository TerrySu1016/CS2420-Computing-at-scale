import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
old=ROOT/'validation/direction_d_launch_v3.json';out=ROOT/'validation/direction_d_launch_v4.json'
assert not out.exists()
assert not (ROOT/'validation/results/direction_d.jsonl').exists()
assert not (ROOT/'.cache/proposalc/direction_d/candidates_seed0.json').exists()
assert not list((ROOT/'validation/results/predecode_control_hw').glob('*/synth_stat.json'))
assert json.loads((ROOT/'validation/results/direction_d_profile_unit.json').read_text())['passed']
launch=json.loads(old.read_text());launch['supersedes_unexecuted_launch_sha256']=hashlib.sha256(old.read_bytes()).hexdigest()
launch['created_utc']=datetime.now(timezone.utc).isoformat()
launch['execution_correction']='Include the predeclared shared activation-predecode control; strongest valid direct baseline and globally provisioned selector implementation. No D or predecode synthesis outcome exists yet.'
for name in ['validation/hardware_cost_profiles.py','validation/test_direction_d_profiles.py','validation/DIRECTION_D_HARDWARE_ADDENDUM.md','hardware/PREDECODE_CONTROL_PROTOCOL.md']:
    launch['source_sha256'][name]=''
for name in launch['source_sha256']:
    p=ROOT/name;h=hashlib.sha256(p.read_bytes()).hexdigest();launch['source_sha256'][name]=h
    archive=ROOT/'validation/source_snapshots'/(h+p.suffix)
    if archive.exists():assert archive.read_bytes()==p.read_bytes()
    else:archive.write_bytes(p.read_bytes())
out.write_text(json.dumps(launch,indent=2));print('D v4 circuit-control options frozen before new synthesis results and all D data.')
