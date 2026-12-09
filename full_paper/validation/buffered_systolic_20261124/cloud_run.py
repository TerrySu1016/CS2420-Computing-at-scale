"""CPU-only continuation of frozen mapped hardware, with no model/GPU work."""
import json,math,os,shutil,subprocess,time,traceback
from pathlib import Path
from run import ROOT,sha,write,run,parse

def main():
    ref=ROOT/'validation/results/buffered_systolic_physical2_20261124'
    out=Path('/opt/cc-hw/output/result');out.mkdir(parents=True,exist_ok=False)
    launch=json.loads((ref/'launch.json').read_text());cases=json.loads((ref/'cases.json').read_text())
    measured=json.loads((ref/'cycles.json').read_text());records=[]
    for name,h in launch['physical_dependencies_sha256'].items():assert sha(ROOT/name)==h
    for name,h in launch['reference_launch']['source_sha256'].items():assert sha(ref/'rtl_source'/name)==h
    for name,h in launch['reference_launch']['vectors_sha256'].items():assert sha(ref/name)==h
    assert sha(ref/'cycles.json')==launch['reference_cycles_sha256']
    for name in ['cases.json','cycles.json','cc0.txt','cc1.txt','weight_audit.json','vectors.json']:shutil.copy2(ref/name,out/name)
    shutil.copytree(ref/'rtl_source',out/'rtl_source');shutil.copytree(ref/'source',out/'source')
    shutil.copytree(ref/'fma',out/'fma')
    launch.update(cloud_started_unix=time.time(),execution='GCP CPU-only continuation; no GPU used',
        versions={k:subprocess.run(cmd,capture_output=True,text=True).stdout.strip() for k,cmd in [('openroad',['openroad','-version']),('verilator',['verilator','--version']),('compiler',['g++','--version'])]},
        cloud_driver_sha256=sha(Path(__file__)),cloud_protocol_sha256=sha(Path(__file__).with_name('CLOUD_CONTINUATION.md')))
    write(out/'launch.json',launch);status=dict(status='running');write(out/'status.json',status)
    try:
        for cc in (0,1):
            old=ref/f'cc{cc}';rec=json.loads((old/'record.json').read_text());d=out/f'cc{cc}';d.mkdir()
            assert sha(old/'mapped.v')==rec['mapped_sha256'];assert sha(old/'rtl_sim.log')==rec['rtl_log_sha256']
            rows,_=parse(old/'rtl_sim.log',cases,cc);assert rows==[r for r in measured if r['cc']==bool(cc)]
            for name in ['mapped.v','synth_stat.json','synth.ys','synth.log','rtl_compile.log','rtl_sim.log']:shutil.copy2(old/name,d/name)
            records.append(rec);write(d/'record.json',rec)
        side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records)/.25))+8
        tb=out/'rtl_source/hardware/tb_buffered_cc_tile.sv';cells=ROOT/'validation/results/hardware_frontend_v2/nangate_cells.v'
        # Validate both mapped designs before spending time on physical repair.
        for rec in records:
            cc=rec['cc'];d=out/f'cc{cc}';print('GATE START',cc,flush=True)
            (d/'tb_gate.sv').write_text(tb.read_text().replace('buffered_cc_tile #(.CC(CC)) dut(.*);','buffered_cc_tile dut(.*);'))
            build=Path('/opt/cc-hw/build')/f'gate{cc}';build.parent.mkdir(parents=True,exist_ok=True)
            run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','4','-CFLAGS','-O0','--output-split','10000','--output-split-cfuncs','1000',f'-GCC={cc}','--Mdir',build,d/'mapped.v',cells,d/'tb_gate.sv'],d/'gate_compile.log',timeout=1800)
            run([build/'Vtb','+vectors='+str(out/f'cc{cc}.txt')],d/'gate_sim.log',timeout=1200)
            rows,_=parse(d/'gate_sim.log',cases,cc);assert rows==[r for r in measured if r['cc']==bool(cc)]
            rec.update(mapped_simulation='passed',gate_completed_unix=time.time());write(d/'record.json',rec);print('GATE PASSED',cc,flush=True)
        flow=out/'rtl_source/hardware/buffered_tile_flow.tcl'
        for rec in records:
            cc=rec['cc'];d=out/f'cc{cc}';print('PHYSICAL START',cc,flush=True)
            run(['openroad','-exit',flow],d/'openroad.log',env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)},timeout=2400)
            rec['physical']=json.loads((d/'physical_metrics.json').read_text());rec['completed_unix']=time.time();write(d/'record.json',rec)
            print('PHYSICAL COMPLETE',cc,rec['physical'],flush=True)
        status.update(status='completed',finished_unix=time.time(),paired_workloads=len(cases),records=records,cycles_sha256=sha(out/'cycles.json'))
    except BaseException as e:status.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:write(out/'status.json',status)

if __name__=='__main__':main()
