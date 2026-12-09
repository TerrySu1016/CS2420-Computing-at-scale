"""Integrated 48-PE array area/timing, using the functional replay sources."""
import hashlib,json,math,os,subprocess,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201/array_physical'
VENDOR=ROOT/'.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB=ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
IP=[VENDOR/n for n in ['HardFloat_primitives.v','HardFloat_rawFN.v','isSigNaNRecFN.v','fNToRecFN.v','recFNToFN.v','recFNToRecFN.v','addRecFN.v','mulRecFN.v','mulAddRecFN.v','RISCV/HardFloat_specialize.v']]
RTL=[ROOT/'hardware'/n for n in ['fp16_ws_tile.sv','lc_shared_frontend.sv','lc_systolic_tile.sv']]

def run(cmd,log,env=None):
    with log.open('w') as f:r=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=3600)
    if r.returncode:raise RuntimeError(str(log))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    result=dict(status='running',started_unix=time.time(),scope='Integrated 4x12 FP16/FP32 compute array including shared precompute, static per-PE selectors and coefficient registers; no SRAM or external memory.',
                library_sha256=hashlib.sha256(LIB.read_bytes()).hexdigest(),
                synthesis_policy='Identical synth -noshare across formats; preserve parallel PE arithmetic rather than SAT-sharing independent PEs.',
                source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),*IP,*RTL]},results=[])
    def save():
        temp=OUT/'result.tmp';temp.write_text(json.dumps(result,indent=2)+'\n');temp.replace(OUT/'result.json')
    save()
    try:
        for lc in (0,1,2):
            d=OUT/f'lc{lc}';d.mkdir(exist_ok=True)
            script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP+RTL))}
chparam -set LC {lc} lc_systolic_tile
hierarchy -check -top lc_systolic_tile
synth -top lc_systolic_tile -flatten -noshare
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {d}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {d}/mapped.v
'''
            (d/'synth.ys').write_text(script);print('SYNTH',lc,flush=True)
            run(['yosys','-s',d/'synth.ys'],d/'synth.log')
            result['results'].append(dict(lc=lc,synthesis=json.loads((d/'stat.json').read_text())['modules']['\\lc_systolic_tile'],
                                          mapped_sha256=hashlib.sha256((d/'mapped.v').read_bytes()).hexdigest()));save()
        side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in result['results'])/.25))+10
        for row in result['results']:
            d=OUT/f"lc{row['lc']}";print('PHYSICAL',row['lc'],side,flush=True)
            flow=(ROOT/'hardware/frontend_flow.tcl').read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',f'set root {ROOT}').replace('link_design cc_frontend','link_design lc_systolic_tile').replace('-period 5.0','-period 10.0').replace('clock_period_ns\\\":5.0','clock_period_ns\\\":10.0')
            (d/'physical.tcl').write_text(flow)
            run(['openroad','-exit',d/'physical.tcl'],d/'physical.log',env={**os.environ,'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)})
            row['physical']=json.loads((d/'physical_metrics.json').read_text());save()
        result['status']='completed'
    except Exception as e:result.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:result['finished_unix']=time.time();save()

if __name__=='__main__':main()
