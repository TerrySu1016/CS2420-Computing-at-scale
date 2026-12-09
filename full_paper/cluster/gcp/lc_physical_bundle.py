"""Bundle the exact OpenROAD binary/runtime and two unstarted physical inputs."""
import hashlib,json,re,subprocess,tarfile
from pathlib import Path
ROOT=Path('/mnt/d/CS2420/Project');OUT=ROOT/'validation/results/lc_20261201/column_cost'
DEST=Path('/mnt/c/Users/86138/AppData/Local/Temp/lc-physical-cloud-20261201');DEST.mkdir(exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
runtime={Path('/usr/bin/openroad')}
for line in subprocess.check_output(['ldd','/usr/bin/openroad'],text=True).splitlines():
    paths=re.findall(r'(/\S+)',line)
    if paths and Path(paths[0]).is_file():runtime.add(Path(paths[0]))
for folder in (Path('/usr/share/tcltk'),Path('/usr/share/openroad')):
    if folder.exists():runtime.update(p for p in folder.rglob('*') if p.is_file())
manifest={'runtime':{p.as_posix():sha(p) for p in runtime},'inputs':{}}
with tarfile.open(DEST/'runtime.tar.gz','w:gz',dereference=True) as tar:
    for p in sorted(runtime):tar.add(p,arcname=p.as_posix().lstrip('/'),recursive=False)
inputs=set((ROOT/'.cache/proposalc/hardware/nangate45').rglob('*'))
inputs={p for p in inputs if p.is_file() and p.suffix in ('.lib','.lef','.tcl')}
for fmt in (2,3):
    d=OUT/f'r128_f{fmt}';assert not (d/'physical_metrics.json').exists()
    inputs.add(d/'mapped.v')
    (d/'physical.tcl').write_bytes((OUT/'r128_f0/physical.tcl').read_bytes());inputs.add(d/'physical.tcl')
with tarfile.open(DEST/'inputs.tar.gz','w:gz') as tar:
    for p in sorted(inputs):
        manifest['inputs'][p.as_posix()]=sha(p);tar.add(p,arcname=p.as_posix().lstrip('/'),recursive=False)
manifest['archives']={p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in DEST.glob('*.tar.gz')}
(DEST/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest['archives']),flush=True)
