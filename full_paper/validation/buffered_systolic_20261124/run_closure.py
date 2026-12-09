"""Resume both final physical designs for identical routed hold repair."""
import json,os,shutil,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path('/opt/cc-hw/source')
sys.path.insert(0,str(ROOT/'validation/buffered_systolic_20261124'))
from run import sha,write,run,parse

def main():
    ref=Path('/opt/cc-hw/output/result');out=Path('/opt/cc-hw/closure/output/result');out.mkdir(parents=True,exist_ok=False)
    initial_status=json.loads((ref/'status.json').read_text());assert initial_status['status']=='completed'
    launch=json.loads((ref/'launch.json').read_text());cases=json.loads((ref/'cases.json').read_text());measured=json.loads((ref/'cycles.json').read_text())
    for name in ['cases.json','cycles.json','cc0.txt','cc1.txt','weight_audit.json','vectors.json']:shutil.copy2(ref/name,out/name)
    for name in ['rtl_source','source','fma']:shutil.copytree(ref/name,out/name)
    shutil.copytree(Path(__file__).parent,out/'hold_source')
    launch.update(closure_started_unix=time.time(),initial_status=initial_status,
                  hold_source_sha256={p.name:sha(p) for p in Path(__file__).parent.iterdir() if p.is_file()})
    write(out/'launch.json',launch);status=dict(status='running');write(out/'status.json',status);records=[]
    try:
        for cc in (0,1):
            old=ref/f'cc{cc}';d=out/f'cc{cc}';d.mkdir();rec=json.loads((old/'record.json').read_text())
            assert rec['mapped_simulation']=='passed' and sha(old/'mapped.v')==rec['mapped_sha256']
            assert rec['physical']['die_side_um']==1286 and rec['physical']['clock_period_ns']==10.0
            rec['initial_physical']=rec.pop('physical');rec['initial_physical_sha256']={n:sha(old/n) for n in ['placed_routed.odb','physical.v','constraints.sdc','physical_metrics.json']}
            for name in ['mapped.v','synth_stat.json','synth.ys','synth.log','rtl_compile.log','rtl_sim.log','gate_compile.log','gate_sim.log','tb_gate.sv']:shutil.copy2(old/name,d/name)
            rec['initial_physical_log']='initial_openroad.log';shutil.copy2(old/'openroad.log',d/'initial_openroad.log')
            print('ROUTED HOLD REPAIR',cc,flush=True)
            run(['openroad','-exit',Path(__file__).with_name('routed_hold.tcl')],d/'openroad.log',env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(d),'CC_HW_INITIAL':str(old)},timeout=1800)
            rec['physical']=json.loads((d/'physical_metrics.json').read_text());rec['physical_netlist_sha256']=sha(d/'physical.v');write(d/'record.json',rec)
            print('ROUTED HOLD COMPLETE',cc,rec['physical'],flush=True);records.append(rec)
        tb=out/'rtl_source/hardware/tb_buffered_cc_tile.sv';cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
        for rec in records:
            cc=rec['cc'];d=out/f'cc{cc}';build=Path('/opt/cc-hw/closure/build')/f'cc{cc}';build.parent.mkdir(parents=True,exist_ok=True)
            (d/'tb_physical.sv').write_text(tb.read_text().replace('buffered_cc_tile #(.CC(CC)) dut(.*);','buffered_cc_tile dut(.*);'))
            print('POST-PHYSICAL GATE',cc,flush=True)
            run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','-CFLAGS','-O0','--output-split','10000','--output-split-cfuncs','1000',f'-GCC={cc}','--Mdir',build,d/'physical.v',cells,d/'tb_physical.sv'],d/'physical_compile.log',timeout=1800)
            run([build/'Vtb','+vectors='+str(out/f'cc{cc}.txt')],d/'physical_sim.log',timeout=1200)
            rows,_=parse(d/'physical_sim.log',cases,cc);assert rows==[r for r in measured if r['cc']==bool(cc)]
            rec.update(post_physical_simulation='passed',completed_unix=time.time());write(d/'record.json',rec);print('POST-PHYSICAL PASSED',cc,flush=True)
        status.update(status='completed',records=records,paired_workloads=len(cases),cycles_sha256=sha(out/'cycles.json'),finished_unix=time.time(),
            both_timing_clean=all(float(r['physical']['worst_slack_ns'])>=0 and float(r['physical']['hold_slack_ns'])>=0 for r in records))
    except BaseException as e:status.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:write(out/'status.json',status)

if __name__=='__main__':main()
