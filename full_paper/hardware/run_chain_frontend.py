"""Local WSL feasibility screen, with independent deletion-list test vectors."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT/'.cache/chain_frontend_20261121'
OUT = ROOT/'validation/results/chain_frontend_20261121'
LIB = ROOT/'.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
RTL = ROOT/'hardware/chain_frontend.sv'
FLOW = ROOT/'hardware/frontend_flow.tcl'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(command, log, env=None):
    with log.open('w') as stream:
        subprocess.run(list(map(str,command)), cwd=ROOT, stdout=stream,
            stderr=subprocess.STDOUT, check=True, timeout=900, env=env)


def testbench(rows, mode, mapped=False):
    rng = random.Random(20261121+rows)
    inputs, bits = (3 if mode==0 else 4), (3 if mode==1 else 2)
    pack = lambda values,width: sum(int(v) << (width*i) for i,v in enumerate(values))
    expected = [0]*(rows*3)
    previous = None
    checks=[]
    for cycle in range(300):
        reset = cycle in (0,1,127,128)
        words = [rng.getrandbits(16) for _ in range(inputs)]
        deleted = [(cycle+r)%4 if cycle<16 else rng.randrange(4) for r in range(rows)]
        enabled = [rng.randrange(2) for _ in range(rows)]
        encoded = [sum((j>=d)<<j for j in range(3)) if mode==1 else d for d in deleted]
        if reset:
            expected=[0]*(rows*3)
        elif previous is not None:
            old_words, old_deleted, old_enable = previous
            for row in range(rows):
                if old_enable[row]:
                    survivors = old_words if mode==0 else [w for j,w in enumerate(old_words) if j!=old_deleted[row]]
                    expected[row*3:row*3+3] = survivors
        checks.append(f"rst={int(reset)}; input_words={inputs*16}'h{pack(words,16):x}; selectors={rows*bits}'h{pack(encoded,bits):x}; row_enable={rows}'h{pack(enabled,1):x}; #5; clk=1; #1; if(output_words !== {rows*48}'h{pack(expected,16):x}) $fatal(1, \"mismatch cycle {cycle}\"); #4; clk=0;")
        previous = ([0]*inputs,[0]*rows,[0]*rows) if reset else (words,deleted,enabled)
    instance = 'chain_frontend dut(.*);' if mapped else f'chain_frontend #(.ROWS({rows}),.MODE({mode})) dut(.*);'
    return f'''module tb;
reg clk=0,rst=0;
reg [{inputs*16-1}:0] input_words=0;
reg [{rows*bits-1}:0] selectors=0;
reg [{rows-1}:0] row_enable=0;
wire [{rows*48-1}:0] output_words;
{instance}
initial begin
{chr(10).join(checks)}
$display("PASS 300 cycles"); $finish;
end
endmodule
'''


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--resume-128',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    BUILD.mkdir(parents=True,exist_ok=True)
    manifest={str(p.relative_to(ROOT)):sha(p) for p in [RTL,FLOW,Path(__file__),ROOT/'hardware/CHAIN_FRONTEND_PROTOCOL.md',LIB]}
    result_path=OUT/('continuation.json' if args.resume_128 else 'result.json')
    if result_path.exists():
        raise RuntimeError('Never overwrite an existing hardware result')
    parent=None
    if args.resume_128:
        parent=json.loads((OUT/'result.json').read_text())
        if parent['status']!='failed':
            raise RuntimeError('Continuation requires a stopped parent')
        for p in [RTL,FLOW,LIB,ROOT/'hardware/CHAIN_FRONTEND_PROTOCOL.md']:
            if parent['source_sha256'][str(p.relative_to(ROOT))]!=sha(p):
                raise RuntimeError('Circuit, constraints or library changed')
    cells=BUILD/'cells.v'
    run(['yosys','-p',f'read_liberty -ignore_miss_func -ignore_miss_dir {LIB}; write_verilog -noattr {cells}'],BUILD/'cells.log')
    result=dict(status='running',started_unix=time.time(),source_sha256=manifest,records=[],
        scope='frontend only; ideal clock; global-route RC; no hardware speedup established')
    if parent:
        result['parent_result_sha256']=sha(OUT/'result.json')
        result['execution_correction']='Interrupted Icarus can exit zero without completing; all 128-row checks require the exact completion marker under Verilator. Parent 128-row logic_passed is invalid without that marker.'
    def save():
        result_path.write_text(json.dumps(result,indent=2)+'\n')
    save()
    try:
        for rows in ((128,) if args.resume_128 else (16,128)):
            batch=[]
            for mode in (0,1,2):
                directory=BUILD/f'r{rows}_m{mode}'
                directory.mkdir(exist_ok=args.resume_128)
                record=dict(rows=rows,mode=mode,status='running')
                result['records'].append(record)
                save()
                (directory/'tb.sv').write_text(testbench(rows,mode))
                run(['iverilog','-g2012','-s','tb','-o',directory/'rtl.vvp',RTL,directory/'tb.sv'],directory/'rtl_compile.log')
                run(['vvp',directory/'rtl.vvp'],directory/'rtl_sim.log')
                if 'PASS 300 cycles' not in (directory/'rtl_sim.log').read_text():
                    raise RuntimeError('RTL simulation did not finish')
                script=f'''read_verilog -sv {RTL}
chparam -set ROWS {rows} -set MODE {mode} chain_frontend
hierarchy -check -top chain_frontend
synth -top chain_frontend -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 5000
read_liberty -lib {LIB}
clean
check -assert
tee -o {directory}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {directory}/mapped.v
'''
                (directory/'synth.ys').write_text(script)
                if not (args.resume_128 and (directory/'stat.json').exists() and (directory/'mapped.v').exists()):
                    run(['yosys','-s',directory/'synth.ys'],directory/'synth.log')
                stat=json.loads((directory/'stat.json').read_text())['modules']['\\chain_frontend']
                actual=sum(v for k,v in stat['num_cells_by_type'].items() if k.startswith('DFF'))
                expected=(48+49*rows) if mode==0 else (64+(52 if mode==1 else 51)*rows)
                if actual != expected:
                    raise RuntimeError(f'Register count {actual} != {expected}')
                (directory/'tb_gate.sv').write_text(testbench(rows,mode,True))
                if rows==128:
                    run(['verilator','--binary','--timing','--top-module','tb','-Wno-fatal','-j','2',
                        '--Mdir',directory/'verilator_obj',directory/'mapped.v',cells,directory/'tb_gate.sv'],directory/'verilator_compile.log')
                    run([directory/'verilator_obj/Vtb'],directory/'verilator_sim.log')
                    simulation_log=directory/'verilator_sim.log'
                else:
                    run(['iverilog','-g2012','-s','tb','-o',directory/'gate.vvp',directory/'mapped.v',cells,directory/'tb_gate.sv'],directory/'gate_compile.log')
                    run(['vvp',directory/'gate.vvp'],directory/'gate_sim.log')
                    simulation_log=directory/'gate_sim.log'
                if 'PASS 300 cycles' not in simulation_log.read_text():
                    raise RuntimeError('Mapped simulation did not finish')
                record.update(status='logic_passed',rtl_and_mapped_cycles=300,flops=actual,
                    synth_area_um2=stat['area'],mapped_sha256=sha(directory/'mapped.v'),
                    mapped_simulation_log_sha256=sha(simulation_log))
                batch.append((record,directory))
                save()
                print('LOGIC',rows,mode,stat['area'],flush=True)
            side=max(75,math.ceil(math.sqrt(max(r['synth_area_um2'] for r,_ in batch)/.25)+8),
                     math.ceil((2+64+rows*(3+1+48))*.56/4+8))
            flow=FLOW.read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',
                'set root $::env(CC_HW_ROOT)').replace('link_design cc_frontend','link_design chain_frontend')
            flow=flow.replace('report_check_types -max_slew -max_capacitance -max_fanout -violators',
                'puts "FINAL_ELECTRICAL_BEGIN"\nreport_check_types -max_slew -max_capacitance -max_fanout -violators\nputs "FINAL_ELECTRICAL_END"')
            path=BUILD/f'flow_r{rows}.tcl'
            path.write_text(flow)
            for record,directory in batch:
                run(['openroad','-exit',path],directory/'openroad.log',
                    {**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(directory),'CC_HW_SIDE':str(side)})
                log=(directory/'openroad.log').read_text()
                final_electrical=log.split('FINAL_ELECTRICAL_BEGIN\n')[1].split('FINAL_ELECTRICAL_END')[0]
                record.update(status='completed',physical=json.loads((directory/'physical_metrics.json').read_text()),
                    physical_flow_sha256=sha(path),physical_netlist_sha256=sha(directory/'physical.v'),
                    electrical_report=final_electrical,electrical_checks_passed='violat' not in final_electrical.lower())
                save()
                print('PHYSICAL',record,flush=True)
        result['status']='completed'
    except BaseException as error:
        result.update(status='failed',error=repr(error))
        raise
    finally:
        result['finished_unix']=time.time()
        save()


if __name__=='__main__':
    main()
