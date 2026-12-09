"""Preserve current and exactly hash-matched earlier local runner sources."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];dest=ROOT/'validation/source_snapshots';dest.mkdir(exist_ok=True)
current=(ROOT/'hardware/run_frontend.py').read_text()
earlier=current.replace('def run(args,log,env=None,timeout=600):','def run(args,log,env=None):').replace(',env=env,timeout=timeout)',',env=env)')
earlier=earlier.replace("    if (out/'record.json').exists():\n        return json.loads((out/'record.json').read_text())\n",'')
earlier=earlier.replace('read_liberty -lib {LIB}\n','').replace('check -assert\n','check\n')
start=earlier.index('    if rows<128:\n');end=earlier.index('    stat=json.loads',start)
earlier=earlier[:start]+"    run(['vvp',out/'gate.vvp'],out/'gate_sim.log')\n"+earlier[end:]
earlier=earlier.replace("    record['mapped_simulator']='Icarus 12.0' if rows<128 else 'Verilator 5.020'\n",'')
candidates={}
for name in ['run_frontend.py','frontend_flow.tcl','cc_frontend.sv','tb_cc_frontend.sv']:
    data=(ROOT/'hardware'/name).read_bytes();candidates[hashlib.sha256(data).hexdigest()]=(name,data)
data=earlier.encode();candidates[hashlib.sha256(data).hexdigest()]=('run_frontend.py',data)
count=0
for path in (ROOT/'validation/results/hardware_frontend_v2').glob('a*_r*/record.json'):
    record=json.loads(path.read_text())
    for name,digest in record['source_sha256'].items():
        assert digest in candidates,(path,name,digest)
        candidate_name,data=candidates[digest];assert candidate_name==name
        (dest/(digest+Path(name).suffix)).write_bytes(data);count+=1
print('Preserved exact hash-matched sources for',count,'hardware source references.')
