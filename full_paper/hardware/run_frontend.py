"""Run inside WSL: python3 hardware/run_frontend.py. No external Python packages."""
import argparse, hashlib, json, math, os, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'validation/results/hardware_frontend_v2'
LIB=ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(args,log,env=None,timeout=600):
    with log.open('w') as f:
        p=subprocess.run([str(x) for x in args],stdout=f,stderr=subprocess.STDOUT,cwd=ROOT,env=env,timeout=timeout)
    if p.returncode:raise RuntimeError(f'{args[0]} failed; inspect {log}')

def one(alpha,rows,physical=True):
    out=BASE/f'a{alpha}_r{rows}';out.mkdir(parents=True,exist_ok=True)
    if (out/'record.json').exists():
        return json.loads((out/'record.json').read_text())
    record={'alpha':alpha,'rows':rows,'word_bits':16,'source_sha256':{p.name:sha(p) for p in [ROOT/'hardware/cc_frontend.sv',ROOT/'hardware/tb_cc_frontend.sv',ROOT/'hardware/frontend_flow.tcl',Path(__file__)]},'liberty_sha256':sha(LIB)}
    record['started_unix']=time.time()
    run(['iverilog','-g2012','-s','tb',f'-Ptb.ALPHA={alpha}',f'-Ptb.ROWS={rows}','-o',out/'rtl.vvp','hardware/cc_frontend.sv','hardware/tb_cc_frontend.sv'],out/'rtl_compile.log')
    run(['vvp',out/'rtl.vvp'],out/'rtl_sim.log')
    script=f'''read_verilog -sv hardware/cc_frontend.sv
chparam -set ALPHA {alpha} -set ROWS {rows} cc_frontend
hierarchy -top cc_frontend
synth -top cc_frontend -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 5000
read_liberty -lib {LIB}
clean
check -assert
tee -o {out}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {out}/mapped.v
'''
    (out/'synth.ys').write_text(script)
    run(['yosys','-s',out/'synth.ys'],out/'synth.log')
    # Convert the Liberty Boolean and FF functions to independent gate models.
    cellpath=BASE/'nangate_cells.v'
    if not cellpath.exists():
        run(['yosys','-p',f'read_liberty -ignore_miss_func -ignore_miss_dir {LIB}; write_verilog -noattr {cellpath}'],BASE/'cell_models.log')
    tb=(ROOT/'hardware/tb_cc_frontend.sv').read_text().replace('cc_frontend #(.ALPHA(ALPHA),.ROWS(ROWS),.W(W)) dut(.*);','cc_frontend dut(.*);')
    (out/'tb_gate.sv').write_text(tb)
    run(['iverilog','-g2012','-s','tb',f'-Ptb.ALPHA={alpha}',f'-Ptb.ROWS={rows}','-o',out/'gate.vvp',out/'mapped.v',cellpath,out/'tb_gate.sv'],out/'gate_compile.log')
    if rows<128:
        run(['vvp',out/'gate.vvp'],out/'gate_sim.log',timeout=120)
    else:
        run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',f'-GALPHA={alpha}',f'-GROWS={rows}','--Mdir',out/'verilator_obj',out/'mapped.v',cellpath,out/'tb_gate.sv'],out/'verilator_compile.log')
        run([out/'verilator_obj/Vtb'],out/'gate_sim_verilator.log',timeout=120)
    stat=json.loads((out/'synth_stat.json').read_text())['modules']['\\cc_frontend']
    record['synthesis']=stat;record['rtl_simulation']='passed 300 cycles';record['mapped_simulation']='passed 300 cycles'
    record['mapped_simulator']='Icarus 12.0' if rows<128 else 'Verilator 5.020'
    record['expected_flops']=alpha*16+rows*(16+1+(int(math.log2(alpha)) if alpha>1 else 0))
    flops=sum(n for name,n in stat['num_cells_by_type'].items() if name.startswith('DFF'))
    assert flops==record['expected_flops'],(flops,record['expected_flops'])
    if physical:
        # Identical die at each row count for all alpha, including alpha=1 baseline.
        # Perimeter accommodates the largest interface at >=0.56 um pin pitch.
        maxpins=2+8*16+rows*(3+1+16)
        # Shared alpha-8 upper-bound area, chosen before v2 physical outcomes.
        side=max(75.,math.ceil(math.sqrt((1200+rows*600)/.25)+8),math.ceil(maxpins*.56/4+8))
        env={**os.environ,'CC_HW_OUT':str(out),'CC_HW_SIDE':str(side)}
        run(['openroad','-exit','hardware/frontend_flow.tcl'],out/'openroad.log',env)
        record['physical']=json.loads((out/'physical_metrics.json').read_text())
    record['finished_unix']=time.time();record['status']='completed'
    (out/'record.json').write_text(json.dumps(record,indent=2))
    print('DONE',alpha,rows,'area',stat.get('area'),record.get('physical'),flush=True)
    return record

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--alphas',type=int,nargs='+',default=[1,2,4,8]);p.add_argument('--rows',type=int,nargs='+',default=[1,16,128]);p.add_argument('--logic-only',action='store_true');a=p.parse_args()
    BASE.mkdir(parents=True,exist_ok=True)
    for rows in a.rows:
        for alpha in a.alphas:one(alpha,rows,not a.logic_only)
