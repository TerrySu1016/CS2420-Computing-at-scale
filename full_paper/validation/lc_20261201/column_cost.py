"""Matched column implementations quantify arithmetic amortization over rows."""
import hashlib,json,math,os,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.array_physical import IP,RTL,LIB,VENDOR
OUT=ROOT/'validation/results/lc_20261201/column_cost'
TOP=ROOT/'hardware/cc_lc_column.sv'

def run(cmd,log,env=None):
    with log.open('w') as f:subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,env=env,check=True,timeout=int(os.environ.get("LC_HW_TIMEOUT_SECONDS","10800")))

def main():
    OUT.mkdir(exist_ok=True)
    result=dict(status='waiting_for_prior_cpu_jobs',rows=[4,16,128],formats={'0':'dense','1':'CC','2':'LC c=1','3':'LC shared c'},
        scope='Complete single-column MAC+frontend+static-selector macro; excludes SRAM and full multi-column fabric. Global-route, ideal clock, no silicon timing/power claim.',
        library_sha256=hashlib.sha256(LIB.read_bytes()).hexdigest(),
        source_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),TOP,*IP,*RTL]},results=[])
    def save():
        p=OUT/'result.tmp';p.write_text(json.dumps(result,indent=2)+'\n');p.replace(OUT/'result.json')
    save()
    try:
        # Avoid overlapping memory-heavy Yosys/Verilator builds on the laptop.
        until=time.monotonic()+7200
        while True:
            prior=[json.loads((OUT.parent/name/'result.json').read_text())['status'] for name in ('array_physical','array_mapped')]
            if all(s=='completed' for s in prior):break
            if 'failed' in prior or time.monotonic()>until:raise RuntimeError('Prior CPU verification not complete')
            time.sleep(15)
        result['status']='running';save()
        for rows in result['rows']:
            for fmt in (0,1,2,3):
                d=OUT/f'r{rows}_f{fmt}';d.mkdir(exist_ok=True);print('COLUMN SYNTH',rows,fmt,flush=True)
                script=f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str,IP+RTL+[TOP]))}
chparam -set ROWS {rows} -set FORMAT {fmt} cc_lc_column
hierarchy -check -top cc_lc_column
synth -top cc_lc_column -flatten -noshare -noabc
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {d}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {d}/mapped.v
'''
                (d/'synth.ys').write_text(script);run(['yosys','-s',d/'synth.ys'],d/'synth.log')
                result['results'].append(dict(rows=rows,format=fmt,synthesis=json.loads((d/'stat.json').read_text())['modules']['\\cc_lc_column'],mapped_sha256=hashlib.sha256((d/'mapped.v').read_bytes()).hexdigest()));save()
            selected=[r for r in result['results'] if r['rows']==rows]
            side=math.ceil(math.sqrt(max(r['synthesis']['area'] for r in selected)/.25))+10
            for row in selected:
                d=OUT/f"r{rows}_f{row['format']}";print('COLUMN PHYSICAL',rows,row['format'],flush=True)
                flow=(ROOT/'hardware/frontend_flow.tcl').read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',f'set root {ROOT}').replace('link_design cc_frontend','link_design cc_lc_column').replace('-period 5.0','-period 10.0').replace('clock_period_ns\\\":5.0','clock_period_ns\\\":10.0')
                (d/'physical.tcl').write_text(flow);run(['openroad','-exit',d/'physical.tcl'],d/'physical.log',env={**os.environ,'CC_HW_OUT':str(d),'CC_HW_SIDE':str(side)})
                row['physical']=json.loads((d/'physical_metrics.json').read_text());save()
        result['status']='completed'
    except Exception as e:result.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:save()

if __name__=='__main__':main()
