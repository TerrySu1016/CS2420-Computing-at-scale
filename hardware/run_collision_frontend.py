"""Run in WSL; shared FP16 pre-adders plus independent receiver selection."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hardware.collision_vectors import testbench, write_vectors

VENDOR = ROOT / '.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB = ROOT / '.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
RTL = ROOT / 'hardware/collision_frontend.sv'
FLOW = ROOT / 'hardware/frontend_flow.tcl'
IP = [VENDOR / name for name in ('HardFloat_primitives.v', 'HardFloat_rawFN.v',
    'isSigNaNRecFN.v', 'fNToRecFN.v', 'recFNToFN.v', 'addRecFN.v', 'RISCV/HardFloat_specialize.v')]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(command, log, env=None, timeout=900):
    with log.open('w') as stream:
        subprocess.run(list(map(str, command)), stdout=stream, stderr=subprocess.STDOUT,
                       cwd=ROOT, check=True, env=env, timeout=timeout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--build', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--parent', help='Preserved failed result for the declared testbench continuation')
    parser.add_argument('--low-opt', action='store_true', help='Compiler-only continuation after mapped C++ compilation timeout')
    args = parser.parse_args()
    build, output = Path(args.build), Path(args.output)
    build.mkdir(parents=True, exist_ok=False)
    output.mkdir(parents=True, exist_ok=False)
    paths = [Path(__file__), RTL, FLOW, ROOT / 'hardware/collision_vectors.py',
        ROOT / 'hardware/fma_vectors.py', ROOT / 'hardware/COLLISION_FRONTEND_PROTOCOL.md',
        ROOT / 'tests/test_collision_vectors.py', LIB, *IP]
    parent = json.loads(Path(args.parent).read_text()) if args.parent else None
    if parent:
        if parent['status'] != 'failed':
            raise ValueError('Only a failed attempt may be continued')
        for p in [RTL, FLOW, LIB, *IP]:
            if sha(p) != parent['source_sha256'][str(p.relative_to(ROOT))]:
                raise ValueError('Circuit, flow or library changed')
        paths.append(ROOT / 'hardware/COLLISION_FRONTEND_CONTINUATION.md')
        if args.low_opt:
            paths.append(ROOT / 'hardware/COLLISION_COMPILER_CONTINUATION.md')
    result = {'status': 'running', 'started_unix': time.time(),
        'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in paths},
        'records': [], 'build_directory': str(build),
        'scope': 'Shared pre-add/selection frontend only; input permutation and MACs excluded; ideal clocks'}
    if parent:
        result['parent_result_sha256'] = sha(args.parent)
        result['continuation'] = 'Explicit testbench input assignments; identical RTL, oracle vectors and physical constraints'
    if args.low_opt:
        result['compiler_continuation'] = 'Verilator make OPT_FAST=-O0 OPT_SLOW=-O0; no RTL, vector, synthesis or placement changes'
    dest = output / 'result.json'
    def save():
        temp = dest.with_suffix('.tmp')
        temp.write_text(json.dumps(result, indent=2)+'\n')
        temp.replace(dest)
    save()
    try:
        cells = build / 'cells.v'
        run(['yosys', '-p', f'read_liberty -ignore_miss_func -ignore_miss_dir {LIB}; write_verilog -noattr {cells}'], build/'cells.log')
        for rows in (16, 128):
            prior = [r for r in parent['records'] if r['rows'] == rows] if parent else []
            if args.low_opt and len(prior) == 3 and all(r['status'] == 'completed' for r in prior):
                for r in prior:
                    old = Path(parent['build_directory']) / f"r{rows}_m{r['mode']}"
                    for name, key in [('mapped.v', 'mapped_sha256'), ('physical.v', 'physical_netlist_sha256'),
                                      ('vectors.txt', 'vector_sha256'), ('mapped_sim.log', 'mapped_log_sha256')]:
                        assert sha(old/name) == r[key], name
                    result['records'].append({**r, 'inherited_from_result_sha256':sha(args.parent),
                                              'artifact_directory':str(old)})
                save()
                continue
            batch = []
            for mode in (0, 1, 2):
                directory = build / f'r{rows}_m{mode}'
                directory.mkdir()
                record = {'rows': rows, 'mode': mode, 'status': 'running',
                    'name': ('ordinary_2of4', 'full_codes', 'budget_codes')[mode]}
                result['records'].append(record)
                save()
                count = write_vectors(directory/'vectors.txt', rows, mode)
                (directory/'tb.sv').write_text(testbench(rows, mode))
                run(['iverilog', '-g2012', '-s', 'tb', '-I', VENDOR, '-I', VENDOR/'RISCV',
                     '-o', directory/'rtl.vvp', *IP, RTL, directory/'tb.sv'], directory/'rtl_compile.log')
                run(['vvp', directory/'rtl.vvp', '+vectors='+str(directory/'vectors.txt')], directory/'rtl_sim.log')
                if f'PASS cycles={count}' not in (directory/'rtl_sim.log').read_text():
                    raise RuntimeError('Incomplete RTL simulation')
                record['rtl_passed'] = True
                save()
                script = f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str, IP))} {RTL}
chparam -set ROWS {rows} -set MODE {mode} collision_frontend
hierarchy -check -top collision_frontend
synth -top collision_frontend -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 5000
read_liberty -lib {LIB}
clean
check -assert
tee -o {directory}/stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {directory}/mapped.v
'''
                (directory/'synth.ys').write_text(script)
                old = Path(parent['build_directory']) / f'r{rows}_m{mode}' if parent else None
                reuse = parent is not None and ((rows == 16 and mode == 0) or
                    (args.low_opt and (old/'mapped.v').exists() and (old/'stat.json').exists()))
                if reuse:
                    assert sha(old/'vectors.txt') == sha(directory/'vectors.txt')
                    for name in ('mapped.v', 'stat.json', 'synth.log'):
                        shutil.copyfile(old/name, directory/name)
                    record['reused_mapping_sha256'] = sha(directory/'mapped.v')
                else:
                    run(['yosys', '-s', directory/'synth.ys'], directory/'synth.log')
                stat = json.loads((directory/'stat.json').read_text())['modules']['\\collision_frontend']
                record.update(synth_area_um2=stat['area'], synth_cells=stat['num_cells'],
                    flops=sum(v for k,v in stat['num_cells_by_type'].items() if k.startswith('DFF')))
                (directory/'tb_gate.sv').write_text(testbench(rows, mode, True))
                compile_flags = ['-MAKEFLAGS', 'OPT_FAST=-O0 OPT_SLOW=-O0'] if args.low_opt else []
                run(['verilator', '--binary', '--timing', '--top-module', 'tb', '-Wno-fatal', '-j', '2', *compile_flags,
                    '--Mdir', directory/'obj', directory/'mapped.v', cells, directory/'tb_gate.sv'], directory/'mapped_compile.log')
                run([directory/'obj/Vtb', '+vectors='+str(directory/'vectors.txt')], directory/'mapped_sim.log')
                if f'PASS cycles={count}' not in (directory/'mapped_sim.log').read_text():
                    raise RuntimeError('Incomplete mapped simulation')
                record.update(status='logic_passed', mapped_passed=True, cycles=count,
                    vector_sha256=sha(directory/'vectors.txt'), mapped_sha256=sha(directory/'mapped.v'),
                    mapped_log_sha256=sha(directory/'mapped_sim.log'))
                save()
                batch.append((record,directory))
                print('LOGIC', rows, mode, record['synth_area_um2'], flush=True)
            side = max(80, math.ceil(math.sqrt(max(r['synth_area_um2'] for r,_ in batch)/.25)+8),
                       math.ceil((130+rows*(8+4+64))*.56/4+8))
            flow = FLOW.read_text().replace('set root [file normalize [file join [file dirname [info script]] ..]]',
                'set root $::env(CC_HW_ROOT)').replace('link_design cc_frontend','link_design collision_frontend')
            flow = flow.replace('report_check_types -max_slew -max_capacitance -max_fanout -violators',
                'puts "ELECTRICAL_BEGIN"\nreport_check_types -max_slew -max_capacitance -max_fanout -violators\nputs "ELECTRICAL_END"')
            flow_path = build / f'flow_r{rows}.tcl'
            flow_path.write_text(flow)
            for record,directory in batch:
                run(['openroad','-exit',flow_path],directory/'physical.log',
                    env={**os.environ,'CC_HW_ROOT':str(ROOT),'CC_HW_OUT':str(directory),'CC_HW_SIDE':str(side)})
                log = (directory/'physical.log').read_text()
                record.update(status='completed', physical=json.loads((directory/'physical_metrics.json').read_text()),
                    physical_flow_sha256=sha(flow_path), physical_netlist_sha256=sha(directory/'physical.v'),
                    electrical_report=log.split('ELECTRICAL_BEGIN\n')[1].split('ELECTRICAL_END')[0])
                save()
                print('PHYSICAL', rows, record['mode'], record['physical'], flush=True)
        result['status'] = 'completed'
    except BaseException as error:
        result.update(status='failed', error=repr(error))
        raise
    finally:
        result['finished_unix'] = time.time()
        save()


if __name__ == '__main__':
    main()
