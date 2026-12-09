"""WSL: clocked RTL/netlist execution and integrated macro physical estimates."""
import argparse,hashlib,json,math,os,re,shutil,subprocess,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
VENDOR=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB=ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
IP=[VENDOR/n for n in ['HardFloat_primitives.v','HardFloat_rawFN.v','isSigNaNRecFN.v','fNToRecFN.v','recFNToFN.v','recFNToRecFN.v','mulAddRecFN.v','RISCV/HardFloat_specialize.v']]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def run(cmd,log,env=None,timeout=3600):
    with log.open('w') as f:p=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=timeout)
    if p.returncode:raise RuntimeError(f'Exit {p.returncode}: {log}')

def parse(log,cases,cc):
    content=log.read_text();rows=[];keys=['id','total_cycles','initial_psum_cycles','map_cycles','weight_cycles','fill_control_cycles','source_word_cycles','source_stall_cycles','run_cycles','output_cycles']
    for line in content.splitlines():
        if line.startswith('CASE '):
            v=dict(zip(keys,map(int,line.split()[1:])));case=cases[v['id']];n=case['tokens'];ii=case['issue_interval'];tiles=3 if cc else 4
            expected=[n,48,4*tiles,tiles,48*n,(48*n-1)//3 if case['source_stalls'] else 0,tiles*((n-1)*ii+18),n]
            assert [v[k] for k in keys[2:]]==expected,(v,expected)
            assert v['total_cycles']==sum(expected)
            rows.append(dict(case,cc=bool(cc),tiles=tiles,**{k:x for k,x in v.items() if k!='id'}))
    outputs=sum(c['tokens']*4*(3 if cc else 4) for c in cases)
    marker=f"PASS cc={cc} cases={len(cases)} cycles={sum(r['total_cycles'] for r in rows)} outputs={outputs} stored={outputs}"
    assert marker in content,marker
    assert len(rows)==len(cases) and [r['id'] for r in rows]==list(range(len(cases)))
    return rows,outputs

def main():
    p=argparse.ArgumentParser();p.add_argument('--vectors',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--rtl-only',action='store_true');p.add_argument('--simulator',choices=['iverilog','verilator'],default='verilator');a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);vec=a.vectors.resolve()
    files=[Path(__file__),Path(__file__).with_name('vectors.py'),Path(__file__).with_name('PROTOCOL.md'),
           *[ROOT/'hardware'/n for n in ['buffered_cc_tile.sv','tb_buffered_cc_tile.sv','buffered_tile_flow.tcl','shared_candidate_feeder.sv','fp16_ws_tile.sv','fma_vectors.py','lm_cc_systolic.py']]]
    for f in files:
        dest=out/'source'/f.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest)
    for f in vec.iterdir():shutil.copy2(f,out/f.name)
    cases=json.loads((out/'cases.json').read_text())
    sources={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    versions={x:subprocess.run([x,v],capture_output=True,text=True).stdout.strip() for x,v in [('yosys','-V'),('openroad','-version'),('verilator','--version'),('iverilog','-V')]}
    launch=dict(started_unix=time.time(),source_sha256=sources,versions=versions,liberty_sha256=sha(LIB),
                hardfloat_sha256={p.relative_to(VENDOR).as_posix():sha(p) for p in VENDOR.rglob('*.v')},
                vectors_sha256={f'cc{cc}.txt':sha(out/f'cc{cc}.txt') for cc in (0,1)},rows=4,columns=12,buffer_tokens=32)
    write(out/'launch.json',launch);status=dict(status='running');write(out/'status.json',status)
    rtl=[out/'source/hardware'/n for n in ['fp16_ws_tile.sv','shared_candidate_feeder.sv','buffered_cc_tile.sv']]
    tb=out/'source/hardware/tb_buffered_cc_tile.sv';flow=out/'source/hardware/buffered_tile_flow.tcl'
    cache=Path('/mnt/c/Users/86138/.cache/proposalc')/out.name;cache.mkdir(parents=True,exist_ok=True)
    records=[];measurements=[]
    try:
        for cc in (0,1):
            d=out/f'cc{cc}';d.mkdir();print('RTL',cc,flush=True)
            if a.simulator=='iverilog':
                run(['iverilog','-g2012','-s','tb',f'-Ptb.CC={cc}','-I',VENDOR,'-I',VENDOR/'RISCV','-o',d/'rtl.vvp',*IP,*rtl,tb],d/'rtl_compile.log')
                command=['vvp',d/'rtl.vvp']
            else:
                build=cache/f'rtl{cc}'
                run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',f'-GCC={cc}',f'-I{VENDOR}',f'-I{VENDOR}/RISCV','--Mdir',build,*IP,*rtl,tb],d/'rtl_compile.log')
                command=[build/'Vtb']
            run([*command,'+vectors='+str(out/f'cc{cc}.txt')],d/'rtl_sim.log')
            rows,outputs=parse(d/'rtl_sim.log',cases,cc);measurements.extend(rows)
            rec=dict(cc=cc,rtl='passed',checked_tile_outputs=outputs,checked_stored_outputs=outputs);records.append(rec)
            write(d/'record.json',rec);print('RTL PASSED',cc,len(rows),outputs,flush=True)
        write(out/'cycles.json',measurements)
        if not a.rtl_only:
            for rec in records:
                cc=rec['cc'];d=out/f'cc{cc}';print('SYNTH',cc,flush=True)
                script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP+rtl))}
chparam -set CC {cc} buffered_cc_tile
hierarchy -check -top buffered_cc_tile
rename -top buffered_cc_tile
synth -top buffered_cc_tile -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {d}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {d}/mapped.v
'''
                (d/'synth.ys').write_text(script);run(['yosys','-s',d/'synth.ys'],d/'synth.log')
                rec['synthesis']=json.loads((d/'synth_stat.json').read_text())['modules']['\\buffered_cc_tile']
                rec['mapped_sha256']=sha(d/'mapped.v');write(d/'record.json',rec)
            side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records)/.25))+8
            for rec in records:
                cc=rec['cc'];d=out/f'cc{cc}';print('PHYSICAL',cc,side,flush=True)
                run(['openroad','-exit',flow],d/'openroad.log',env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)})
                rec['physical']=json.loads((d/'physical_metrics.json').read_text());write(d/'record.json',rec)
                print('GATE',cc,flush=True)
                gate=tb.read_text().replace('buffered_cc_tile #(.CC(CC)) dut(.*);','buffered_cc_tile dut(.*);');(d/'tb_gate.sv').write_text(gate)
                build=cache/f'gate{cc}';cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
                run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',f'-GCC={cc}','--Mdir',build,d/'mapped.v',cells,d/'tb_gate.sv'],d/'gate_compile.log')
                run([build/'Vtb','+vectors='+str(out/f'cc{cc}.txt')],d/'gate_sim.log')
                rows,_=parse(d/'gate_sim.log',cases,cc)
                assert rows==[r for r in measurements if r['cc']==bool(cc)]
                rec.update(mapped_simulation='passed',completed_unix=time.time());write(d/'record.json',rec)
                print('COMPLETED',cc,rec['physical'],flush=True)
        assert all(sha(ROOT/n)==h for n,h in sources.items())
        status.update(status='rtl_completed' if a.rtl_only else 'completed',finished_unix=time.time(),paired_workloads=len(cases),records=records,cycles_sha256=sha(out/'cycles.json'))
    except BaseException as e:status.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:write(out/'status.json',status)

if __name__=='__main__':main()
