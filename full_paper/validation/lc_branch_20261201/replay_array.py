"""Independent oracle replay with unchanged LC RTL and actual branch operands."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.run_array import testbench,IP,RTL,VENDOR
OUT=ROOT/'validation/results/lc_branch_20261201/array'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--physical',action='store_true');args=parser.parse_args()
    manifest=json.loads((OUT/'manifest.json').read_text())
    previous=json.loads((ROOT/'validation/results/lc_20261201/array/result.json').read_text())
    for p in [*IP,*RTL]:assert previous['source_sha256'][p.relative_to(ROOT).as_posix()]==sha(p)
    state=dict(status='running',scope='Actual branch weights and dense held-out operands; RTL functional simulation, not silicon or memory-system timing.',
               architecture_unchanged=True,manifest_sha256=sha(OUT/'manifest.json'),results=[])
    resultfile=OUT/('postphysical.json' if args.physical else 'result.json')
    if args.physical:
        state['scope']='Actual imported-LC operands in the existing placed/routed netlist; zero-delay functional replay, not SDF timing or silicon.'
        previous_physical=json.loads((ROOT/'validation/results/lc_20261201/array_postphysical/result.json').read_text())
    for lc in (0,1):
        d=OUT/(f'physical_lc{lc}' if args.physical else f'lc{lc}');d.mkdir(exist_ok=True);tb=d/'tb.sv'
        code=testbench(lc)
        if args.physical:code=code.replace(f'lc_systolic_tile #(.LC({lc})) dut(.*);','lc_systolic_tile dut(.*);')
        tb.write_text(code)
        build=Path('/tmp/lc_branch_array')/d.name;build.parent.mkdir(exist_ok=True)
        cmd=['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','--output-split','20000',
             f'-I{VENDOR}',f'-I{VENDOR}/RISCV','--Mdir',str(build),*map(str,IP),*map(str,RTL),str(tb)]
        if args.physical:
            netlist=ROOT/f'validation/results/lc_20261201/array_physical/lc{lc}/physical.v'
            assert sha(netlist)==next(r['physical_sha256'] for r in previous_physical['results'] if r['lc']==lc)
            cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
            assert sha(cells)==previous_physical['cell_models_sha256']
            cmd=['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','--output-split','10000',
                 '--Mdir',str(build),str(cells),str(netlist),str(tb)]
        with (d/'compile.log').open('w') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=1200)
        with (d/'sim.log').open('w') as f:subprocess.run([str(build/'Vtb'),'+vectors='+str(OUT/f'lc{lc}.txt')],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=900)
        key='lc' if lc else 'dense';n=sum(c[key]['checked_fp32_outputs'] for c in manifest['cases'])
        expected=f"PASS lc={lc} cycles={manifest['trace_cycles'][str(lc)]} outputs={n}"
        assert expected in (d/'sim.log').read_text()
        entry=dict(format=key,status='passed',outputs=n,log_sha256=sha(d/'sim.log'),binary_sha256=sha(build/'Vtb'))
        if args.physical:entry['physical_sha256']=sha(netlist)
        state['results'].append(entry)
        resultfile.write_text(json.dumps(state,indent=2)+'\n');print(expected,flush=True)
    state['status']='completed';resultfile.write_text(json.dumps(state,indent=2)+'\n')


if __name__=='__main__':main()
