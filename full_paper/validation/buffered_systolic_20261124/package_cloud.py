"""Freeze only hardware data/tools, never model credentials or user secrets."""
import hashlib,json,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
out=Path('C:/Users/86138/AppData/Local/cc-research-cache/buffered-systolic-cloud-20261124');out.mkdir(parents=True,exist_ok=True)
archive=out/'input-v2.tar.gz'
if archive.exists():raise RuntimeError('Do not overwrite immutable input')
base=ROOT/'validation/results/buffered_systolic_physical2_20261124'
paths=[p for p in base.rglob('*') if p.is_file()]
paths += [p for p in (ROOT/'.cache/proposalc/hardware/nangate45').rglob('*') if p.is_file()]
paths += [p for p in (ROOT/'validation/buffered_systolic_20261124').iterdir() if p.is_file()]
paths += [ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v',ROOT/'.cache/proposalc/hardware/openroad_26Q2-1164-g08f67ee5ec_amd64-ubuntu-24.04.deb']
manifest={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))}
mp=out/'input-manifest-v2.json';mp.write_text(json.dumps(manifest,indent=2)+'\n')
with tarfile.open(archive,'x:gz',compresslevel=5) as t:
    for name in manifest:t.add(ROOT/name,arcname=name,recursive=False)
    t.add(mp,arcname='input-manifest.json')
receipt=dict(sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),bytes=archive.stat().st_size,members=len(manifest),path=str(archive))
(out/'input-receipt-v2.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
