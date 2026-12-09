import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
old=ROOT/'validation/direction_b_launch_v2.json';out=ROOT/'validation/direction_b_launch_v3.json'
assert not out.exists()
ledger=ROOT/'validation/results/direction_b.jsonl'
if ledger.exists():assert not any(json.loads(x)['status']=='completed' for x in ledger.read_text().splitlines())
check=json.loads((ROOT/'validation/results/pair_lsa_unit.json').read_text());assert check['passed']
bench=json.loads((ROOT/'validation/results/pair_lsa_benchmark.json').read_text());assert bench['same_ordered_pairs_as_official']
launch=json.loads(old.read_text());launch['supersedes_launch_sha256']=hashlib.sha256(old.read_bytes()).hexdigest()
launch['created_utc']=datetime.now(timezone.utc).isoformat()
launch['execution_change']='Batched alpha=2 RIA-style pair objective; new calibration cache; no B quality outcome observed. See DIRECTION_B_BATCHED_PAIRING.md.'
for name in ['ccpack/pair_lsa.py','validation/test_pair_lsa.py','validation/DIRECTION_B_BATCHED_PAIRING.md']:
    launch['source_sha256'][name]=''
for name in launch['source_sha256']:
    p=ROOT/name;h=hashlib.sha256(p.read_bytes()).hexdigest();launch['source_sha256'][name]=h
    archive=ROOT/'validation/source_snapshots'/(h+p.suffix)
    if archive.exists():assert archive.read_bytes()==p.read_bytes()
    else:archive.write_bytes(p.read_bytes())
launch['execution_validation_sha256']={n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in ['validation/results/pair_lsa_unit.json','validation/results/pair_lsa_benchmark.json']}
out.write_text(json.dumps(launch,indent=2));print('B batched pair scoring frozen before quality outcomes.')
