"""Independently simulate the frozen mapped netlist using Icarus Verilog."""
import hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'validation/results/ws_tile_v2/a1'
OUT=ROOT/'validation/results/ws_tile_gate_crosscheck'
CELLS=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'

def main():
    OUT.mkdir(exist_ok=False)
    commands=[('compile',['iverilog','-g2012','-s','tb','-Ptb.ALPHA=1','-o',OUT/'mapped.vvp',SRC/'mapped.v',CELLS,SRC/'tb_gate.sv']),
              ('simulate',['vvp',OUT/'mapped.vvp','+vectors='+str(SRC/'vectors.txt')])]
    records=[]
    for name,cmd in commands:
        start=time.time()
        with (OUT/(name+'.log')).open('w') as f:
            p=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT)
        records.append({'name':name,'exit_code':p.returncode,'seconds':time.time()-start})
        print(name,p.returncode,flush=True)
        if p.returncode:break
    paths=[Path(__file__),SRC/'mapped.v',SRC/'tb_gate.sv',SRC/'vectors.txt',CELLS]
    (OUT/'record.json').write_text(json.dumps({'commands':records,'source_sha256':{
        str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}},indent=2)+'\n')

if __name__=='__main__':main()
