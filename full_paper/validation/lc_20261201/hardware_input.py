"""Package only the unchanged hardware inputs for parallel CPU synthesis."""
import hashlib,json,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];STAGE=ROOT/'.cache/lc-deploy-20261201/hardware128'
STAGE.mkdir(parents=True,exist_ok=True)
files={p.relative_to(ROOT).as_posix():p.read_bytes() for p in (ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source').rglob('*') if p.is_file()}
for name in ('fp16_ws_tile.sv','lc_shared_frontend.sv','lc_systolic_tile.sv','cc_lc_column.sv'):
    files['hardware/'+name]=(ROOT/'hardware'/name).read_bytes()
name='.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib';files[name]=(ROOT/name).read_bytes()
base='validation/results/lc_20261201/column_cost/'
script=(ROOT/base/'r128_f1/synth.ys').read_text()
for fmt in (2,3):
    files[base+f'r128_f{fmt}/synth.ys']=script.replace('-set FORMAT 1','-set FORMAT '+str(fmt)).replace('r128_f1','r128_f'+str(fmt)).encode()
manifest={'files':{k:hashlib.sha256(v).hexdigest() for k,v in files.items()},'scope':'Same RTL, Liberty, parameters and Yosys commands; CPU execution host only changes.'}
files['hardware_input_manifest.json']=json.dumps(manifest,indent=2).encode()
archive=STAGE/'input.tar.gz'
import io
with tarfile.open(archive,'w:gz') as tar:
    for name,data in files.items():
        info=tarfile.TarInfo(name);info.size=len(data);tar.addfile(info,io.BytesIO(data))
print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}))
