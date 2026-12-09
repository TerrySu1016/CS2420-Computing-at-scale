"""Replay the independent array oracle against physical-optimization netlists."""
import hashlib,json,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.run_array import testbench
OUT=ROOT/'validation/results/lc_20261201/array_postphysical'
PHY=OUT.parent/'array_physical';VEC=OUT.parent/'array'
CELLS=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    OUT.mkdir(exist_ok=True)
    manifest=json.loads((VEC/'manifest.json').read_text())
    physical=json.loads((PHY/'result.json').read_text());assert physical['status']=='completed'
    state={'status':'running','scope':'Zero-delay replay after physical buffer/size optimization; not SDF timing simulation.',
           'source_sha256':sha(Path(__file__)),'cell_models_sha256':sha(CELLS),'manifest_sha256':sha(VEC/'manifest.json'),'results':[]}
    def save():
        p=OUT/'result.tmp';p.write_text(json.dumps(state,indent=2)+'\n');p.replace(OUT/'result.json')
    save()
    try:
        for lc in (0,1,2):
            source=PHY/f'lc{lc}/physical.v';before=sha(source)
            d=OUT/f'lc{lc}';d.mkdir(exist_ok=True)
            tb=d/'tb.sv';tb.write_text(testbench(lc).replace(f'lc_systolic_tile #(.LC({lc})) dut(.*);','lc_systolic_tile dut(.*);'))
            build=Path('/tmp/lc_array_postphysical')/f'lc{lc}';build.parent.mkdir(exist_ok=True)
            command=['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','--output-split','10000',
                     '--Mdir',str(build),str(CELLS),str(source),str(tb)]
            print('COMPILE POSTPHYSICAL',lc,flush=True)
            with (d/'compile.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
            with (d/'sim.log').open('w') as log:
                subprocess.run([str(build/'Vtb'),'+vectors='+str(VEC/f'lc{lc}.txt')],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
            key='lc_fixed' if lc==2 else 'lc' if lc else 'dense'
            count=sum(c[key]['checked_fp32_outputs'] for c in manifest['cases'])
            expected=f"PASS lc={lc} cycles={manifest['trace_cycles'][str(lc)]} outputs={count}"
            assert expected in (d/'sim.log').read_text() and sha(source)==before
            state['results'].append({'lc':lc,'status':'passed','checked_outputs':count,'physical_sha256':before,'trace_cycles':manifest['trace_cycles'][str(lc)]})
            save();print(expected,flush=True)
        state['status']='completed'
    except Exception as exc:
        state.update(status='failed',error=repr(exc),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
