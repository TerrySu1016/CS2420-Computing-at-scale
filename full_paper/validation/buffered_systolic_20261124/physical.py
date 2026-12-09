"""Common-FMA synthesis continuation; reuses completed clocked RTL evidence."""
import argparse,concurrent.futures,json,math,os,shutil,sys,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from run import ROOT,VENDOR,LIB,IP,sha,write,run,parse

def main():
    p=argparse.ArgumentParser();p.add_argument('--reference',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);ref=a.reference.resolve()
    cache=Path('/mnt/c/Users/86138/.cache/proposalc')/out.name;cache.mkdir(parents=True,exist_ok=True)
    paths=[Path(__file__),Path(__file__).with_name('run.py'),Path(__file__).with_name('HIERARCHICAL_FLOW_EXTENSION.md'),ROOT/'hardware/buffered_fma_core.sv']
    launch=dict(started_unix=time.time(),reference=str(ref),liberty_sha256=sha(LIB),source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in paths})
    for pth in paths:
        dest=out/'source'/pth.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(pth,dest)
    tech=ROOT/'.cache/proposalc/hardware/nangate45'
    launch['physical_dependencies_sha256']={p.relative_to(ROOT).as_posix():sha(p) for p in [LIB,tech/'lef/NangateOpenCellLibrary.tech.lef',tech/'lef/NangateOpenCellLibrary.macro.mod.lef',tech/'setRC.tcl',tech/'make_tracks.tcl',ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v']}
    write(out/'launch.json',launch);status=dict(status='preparing');write(out/'status.json',status)
    try:
        fma=out/'fma';fma.mkdir()
        script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP))} {out}/source/hardware/buffered_fma_core.sv
hierarchy -check -top buffered_fma_core
synth -top buffered_fma_core -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {fma}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {fma}/mapped.v
'''
        (fma/'synth.ys').write_text(script);print('COMMON FMA SYNTH',flush=True);run(['yosys','-s',fma/'synth.ys'],fma/'synth.log')
        launch['fma_mapped_sha256']=sha(fma/'mapped.v');write(out/'launch.json',launch)
        # A preparation can safely wait for the independent reference RTL run.
        deadline=time.monotonic()+1800
        while not (ref/'cycles.json').exists():
            if time.monotonic()>deadline:raise RuntimeError('Reference RTL not complete within 30 minutes')
            state=json.loads((ref/'status.json').read_text())
            if state['status']=='failed':raise RuntimeError('Reference failed before publishing RTL cycles')
            time.sleep(5)
        ref_launch=json.loads((ref/'launch.json').read_text())
        for name,h in ref_launch['source_sha256'].items():assert sha(ref/'source'/name)==h
        for name,h in ref_launch['vectors_sha256'].items():assert sha(ref/name)==h
        for name in ['cases.json','cc0.txt','cc1.txt','vectors.json','weight_audit.json','cycles.json']:shutil.copy2(ref/name,out/name)
        shutil.copytree(ref/'source',out/'rtl_source')
        cases=json.loads((out/'cases.json').read_text());measurements=json.loads((out/'cycles.json').read_text());records=[]
        for cc in (0,1):
            d=out/f'cc{cc}';d.mkdir();old=ref/f'cc{cc}'
            rows,outputs=parse(old/'rtl_sim.log',cases,cc)
            assert rows==[r for r in measurements if r['cc']==bool(cc)]
            for name in ['rtl_compile.log','rtl_sim.log']:shutil.copy2(old/name,d/name)
            records.append(dict(cc=cc,rtl='passed',rtl_reused_from=str(old),rtl_log_sha256=sha(old/'rtl_sim.log'),checked_tile_outputs=outputs,checked_stored_outputs=outputs))
        launch.update(reference_launch=ref_launch,reference_cycles_sha256=sha(ref/'cycles.json'),rows=4,columns=12,buffer_tokens=32)
        write(out/'launch.json',launch)
        core=(ref/'source/hardware/fp16_ws_tile.sv').read_text()
        start=core.index('      wire [16:0] x16_rec,w16_rec;');end=core.index('      always @(posedge clk)',start)
        replacement='''      wire [31:0] out_bits;
      buffered_fma_core common_fma(.selected(selected),.weight_word(weight_q),.partial_sum(sums[r][c]),.result(out_bits));
'''
        (out/'fp16_ws_tile_hier.sv').write_text(core[:start]+replacement+core[end:])
        (out/'fma_blackbox.sv').write_text('(* blackbox *) module buffered_fma_core(input [15:0] selected,weight_word,input [31:0] partial_sum,output [31:0] result); endmodule\n')
        rtl=[out/'fma_blackbox.sv',out/'fp16_ws_tile_hier.sv',out/'rtl_source/hardware/shared_candidate_feeder.sv',out/'rtl_source/hardware/buffered_cc_tile.sv']
        for rec in records:
            cc=rec['cc'];d=out/f'cc{cc}';print('INTEGRATED SYNTH',cc,flush=True)
            script=f'''read_verilog -sv {' '.join(map(str,rtl))}
chparam -set CC {cc} buffered_cc_tile
hierarchy -check -top buffered_cc_tile
rename -top buffered_cc_tile
synth -top buffered_cc_tile -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_verilog -overwrite {fma}/mapped.v
read_liberty -lib {LIB}
hierarchy -check -top buffered_cc_tile
flatten
clean
check -assert
tee -o {d}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {d}/mapped.v
'''
            (d/'synth.ys').write_text(script);run(['yosys','-s',d/'synth.ys'],d/'synth.log')
            rec['synthesis']=json.loads((d/'synth_stat.json').read_text())['modules']['\\buffered_cc_tile'];rec['mapped_sha256']=sha(d/'mapped.v')
            assert all(not k.startswith('$') and k!='buffered_fma_core' for k in rec['synthesis']['num_cells_by_type'])
            write(d/'record.json',rec)
        side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records)/.25))+8
        flow=out/'rtl_source/hardware/buffered_tile_flow.tcl'
        def physical(rec):
            cc=rec['cc'];d=out/f'cc{cc}';print('PHYSICAL',cc,side,flush=True)
            run(['openroad','-exit',flow],d/'openroad.log',env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)})
            rec['physical']=json.loads((d/'physical_metrics.json').read_text());write(d/'record.json',rec)
            print('PHYSICAL COMPLETE',cc,rec['physical'],flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(physical,r) for r in records]
            # Both futures are inspected, including failures.
            errors=[]
            for f in fs:
                try:f.result()
                except BaseException as e:errors.append(repr(e))
            if errors:raise RuntimeError(errors)
        tb=out/'rtl_source/hardware/tb_buffered_cc_tile.sv';cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
        for rec in records:
            cc=rec['cc'];d=out/f'cc{cc}';print('GATE',cc,flush=True)
            (d/'tb_gate.sv').write_text(tb.read_text().replace('buffered_cc_tile #(.CC(CC)) dut(.*);','buffered_cc_tile dut(.*);'))
            build=cache/f'gate{cc}'
            run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','-CFLAGS','-O0','--output-split','10000','--output-split-cfuncs','1000',f'-GCC={cc}','--Mdir',build,d/'mapped.v',cells,d/'tb_gate.sv'],d/'gate_compile.log')
            run([build/'Vtb','+vectors='+str(out/f'cc{cc}.txt')],d/'gate_sim.log')
            rows,_=parse(d/'gate_sim.log',cases,cc);assert rows==[r for r in measurements if r['cc']==bool(cc)]
            rec.update(mapped_simulation='passed',completed_unix=time.time());write(d/'record.json',rec);print('GATE PASSED',cc,flush=True)
        assert all(sha(ROOT/n)==h for n,h in launch['source_sha256'].items())
        status.update(status='completed',finished_unix=time.time(),paired_workloads=len(cases),records=records,cycles_sha256=sha(out/'cycles.json'))
    except BaseException as e:status.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:write(out/'status.json',status)

if __name__=='__main__':main()
