"""Replay complete connected-array vectors through the mapped Nangate netlists."""
import hashlib,json,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.run_array import testbench
OUT=ROOT/'validation/results/lc_20261201/array_mapped'
PHY=ROOT/'validation/results/lc_20261201/array_physical'
VEC=ROOT/'validation/results/lc_20261201/array'
CELLS=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    OUT.mkdir(exist_ok=True);manifest=json.loads((VEC/'manifest.json').read_text())
    state=dict(status='running',scope='Zero-delay mapped-netlist functional replay, not SDF timing simulation.',cell_models_sha256=sha(CELLS),source_sha256=sha(Path(__file__)),results=[])
    def save():(OUT/'result.json').write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        for lc in (0,1,2):
            deadline=time.monotonic()+3600
            while True:
                r=json.loads((PHY/'result.json').read_text())
                entry=next((x for x in r['results'] if x['lc']==lc),None)
                if entry:break
                if r['status']=='failed' or time.monotonic()>deadline:raise RuntimeError('Mapped source unavailable')
                time.sleep(10)
            mapped=PHY/f'lc{lc}/mapped.v';assert sha(mapped)==entry['mapped_sha256']
            d=OUT/f'lc{lc}';d.mkdir(exist_ok=True)
            tb=d/'tb.sv';tb.write_text(testbench(lc).replace(f'lc_systolic_tile #(.LC({lc})) dut(.*);','lc_systolic_tile dut(.*);'))
            build=Path('/tmp/lc_array_mapped')/f'lc{lc}';build.parent.mkdir(exist_ok=True)
            cmd=['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','3','--output-split','10000','--Mdir',str(build),str(CELLS),str(mapped),str(tb)]
            print('COMPILE MAPPED',lc,flush=True)
            with (d/'compile.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=3600)
            print('REPLAY MAPPED',lc,flush=True)
            with (d/'sim.log').open('w') as f:subprocess.run([str(build/'Vtb'),'+vectors='+str(VEC/f'lc{lc}.txt')],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=1800)
            name='lc_fixed' if lc==2 else 'lc' if lc else 'dense';outputs=sum(c[name]['checked_fp32_outputs'] for c in manifest['cases'])
            expected=f"PASS lc={lc} cycles={manifest['trace_cycles'][str(lc)]} outputs={outputs}";assert expected in (d/'sim.log').read_text()
            state['results'].append(dict(lc=lc,status='passed',checked_outputs=outputs,trace_cycles=manifest['trace_cycles'][str(lc)],mapped_sha256=sha(mapped)));save();print(expected,flush=True)
        state['status']='completed'
    except Exception as e:state.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
