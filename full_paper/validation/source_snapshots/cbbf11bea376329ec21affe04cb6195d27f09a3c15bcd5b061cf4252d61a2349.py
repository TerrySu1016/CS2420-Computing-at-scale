"""Run in WSL; validate and synthesize four single-PE arithmetic anchors."""
import hashlib
import json
import math
import os
import subprocess
import time
from pathlib import Path

from fma_vectors import write_vectors

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'validation/results/fp_mac'
VENDOR = ROOT / '.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB = ROOT / '.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
RTL = ROOT / 'hardware/fp16_fma_pe.sv'
TB = ROOT / 'hardware/tb_fp16_fma_pe.sv'
IP = [VENDOR / name for name in ['HardFloat_primitives.v', 'HardFloat_rawFN.v',
      'isSigNaNRecFN.v', 'fNToRecFN.v', 'recFNToFN.v', 'recFNToRecFN.v',
      'mulAddRecFN.v', 'RISCV/HardFloat_specialize.v']]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(args, log, env=None, timeout=600):
    with log.open('w') as stream:
        process = subprocess.run([str(x) for x in args], cwd=ROOT, stdout=stream,
                                 stderr=subprocess.STDOUT, env=env, timeout=timeout)
    if process.returncode:
        raise RuntimeError(f'Exit {process.returncode}; inspect {log}')


def main():
    BASE.mkdir(parents=True, exist_ok=True)
    paths = [RTL, TB, Path(__file__), ROOT / 'hardware/fma_vectors.py',
             ROOT / 'hardware/FP_MAC_PROTOCOL.md', ROOT / 'hardware/frontend_flow.tcl', *IP]
    sources = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    archived = ROOT / 'validation/source_snapshots'
    for path in paths:
        destination = archived / (sha(path) + path.suffix)
        if not destination.exists():
            destination.write_bytes(path.read_bytes())
    cellpath = ROOT / 'validation/results/hardware_frontend_v2/nangate_cells.v'
    assert cellpath.exists()
    records = []
    for alpha in [1, 2, 4, 8]:
        out = BASE / f'a{alpha}'
        out.mkdir(exist_ok=True)
        record_path = out / 'record.json'
        if record_path.exists():
            record = json.loads(record_path.read_text())
            assert record['source_sha256'] == sources
            records.append(record)
            continue
        record = {'alpha': alpha, 'started_unix': time.time(), 'source_sha256': sources,
                  'liberty_sha256': sha(LIB), 'hardfloat_manifest_sha256': sha(VENDOR.parent.parent / 'manifest.json'),
                  'number_format': 'FP16 activation and weight, FP32 partial sum and fused result, RNE'}
        count = write_vectors(out / 'vectors.txt', alpha)
        record['vector_sha256'] = sha(out / 'vectors.txt')
        record['vector_count'] = count
        print('START RTL', alpha, count, flush=True)
        run(['iverilog', '-g2012', '-s', 'tb', f'-Ptb.ALPHA={alpha}', '-I', VENDOR,
             '-I', VENDOR / 'RISCV', '-o', out / 'rtl.vvp', *IP, RTL, TB], out / 'rtl_compile.log')
        run(['vvp', out / 'rtl.vvp', '+vectors=' + str(out / 'vectors.txt')], out / 'rtl_sim.log')
        assert f'vectors={count}' in (out / 'rtl_sim.log').read_text()
        record['rtl_simulation'] = 'passed'
        script = f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str, IP))} {RTL}
chparam -set ALPHA {alpha} fp16_fma_pe
hierarchy -check -top fp16_fma_pe
synth -top fp16_fma_pe -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 5000
read_liberty -lib {LIB}
clean
check -assert
tee -o {out}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {out}/mapped.v
'''
        (out / 'synth.ys').write_text(script)
        print('START SYNTH', alpha, flush=True)
        run(['yosys', '-s', out / 'synth.ys'], out / 'synth.log')
        stat = json.loads((out / 'synth_stat.json').read_text())['modules']['\\fp16_fma_pe']
        record['synthesis'] = stat
        record['expected_flops'] = alpha * 16 + 80 + (int(math.log2(alpha)) if alpha > 1 else 0)
        flops = sum(n for name, n in stat['num_cells_by_type'].items() if name.startswith('DFF'))
        assert flops == record['expected_flops'], (flops, record['expected_flops'])
        gate_tb = TB.read_text().replace('fp16_fma_pe #(.ALPHA(ALPHA)) dut(.*);', 'fp16_fma_pe dut(.*);')
        (out / 'tb_gate.sv').write_text(gate_tb)
        print('START GATE', alpha, flush=True)
        run(['verilator', '--binary', '--timing', '--top-module', 'tb', '-Wno-fatal', '-j', '2',
             f'-GALPHA={alpha}', '--Mdir', out / 'verilator_obj', out / 'mapped.v',
             cellpath, out / 'tb_gate.sv'], out / 'gate_compile.log')
        run([out / 'verilator_obj/Vtb', '+vectors=' + str(out / 'vectors.txt')], out / 'gate_sim.log')
        assert f'vectors={count}' in (out / 'gate_sim.log').read_text()
        record['mapped_simulation'] = 'passed'
        record['status'] = 'logic_completed'
        record_path.write_text(json.dumps(record, indent=2))
        records.append(record)
        print('LOGIC DONE', alpha, stat['area'], flush=True)
    side = math.ceil(math.sqrt(max(r['synthesis']['area'] for r in records) / .25) + 12)
    # Identical flow and constraints except top module and a common PE-sized die.
    flow = (ROOT / 'hardware/frontend_flow.tcl').read_text()
    flow = flow.replace('set root [file normalize [file join [file dirname [info script]] ..]]',
                        'set root $::env(CC_HW_ROOT)')
    flow = flow.replace('link_design cc_frontend', 'link_design fp16_fma_pe')
    flow_path = BASE / 'physical_flow.tcl'
    flow_path.write_text(flow)
    for record in records:
        if record['status'] == 'completed':
            continue
        out = BASE / f"a{record['alpha']}"
        env = {**os.environ, 'CC_HW_OUT': str(out), 'CC_HW_SIDE': str(side), 'CC_HW_ROOT': str(ROOT)}
        print('START PHYSICAL', record['alpha'], 'common die', side, flush=True)
        run(['openroad', '-exit', flow_path], out / 'openroad.log', env=env)
        record['physical'] = json.loads((out / 'physical_metrics.json').read_text())
        record['physical_flow_sha256'] = sha(flow_path)
        record['status'] = 'completed'
        record['finished_unix'] = time.time()
        (out / 'record.json').write_text(json.dumps(record, indent=2))
        print('PHYSICAL DONE', record['alpha'], record['physical'], flush=True)


if __name__ == '__main__':
    main()
