"""WSL: activation-predecode control, matched 32-receiver floorplan."""
import json
import math
import os
import time
from pathlib import Path

from shared_selection_vectors import write_vectors
from run_fp_mac import IP, LIB, ROOT, VENDOR, run, sha

BASE = ROOT / 'validation/results/predecode_control_hw'
RTL = ROOT / 'hardware/fp16_predecoded_selection.sv'
PE = ROOT / 'hardware/fp16_fma_pe.sv'
TB = ROOT / 'hardware/tb_fp16_shared_selection.sv'
ROWS = 32
CASES = [(1, 1), (2, 1)]
PERIOD = 10.0


def main():
    BASE.mkdir(parents=True, exist_ok=True)
    paths = [Path(__file__), RTL, PE, TB, ROOT / 'hardware/shared_selection_vectors.py',
             ROOT / 'hardware/fma_vectors.py', ROOT / 'hardware/run_fp_mac.py',
             ROOT / 'hardware/frontend_flow.tcl', ROOT / 'hardware/SHARED_SELECTION_PROTOCOL.md', ROOT / 'hardware/PREDECODE_CONTROL_PROTOCOL.md', *IP]
    sources = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    for path in paths:
        archived = ROOT / 'validation/source_snapshots' / (sha(path) + path.suffix)
        if archived.exists():
            assert archived.read_bytes() == path.read_bytes()
        else:
            archived.write_bytes(path.read_bytes())
    launch = BASE / 'launch.json'
    if launch.exists():
        assert json.loads(launch.read_text())['source_sha256'] == sources
    else:
        launch.write_text(json.dumps({'created_unix': time.time(), 'source_sha256': sources,
                                     'rows': ROWS, 'cases': CASES, 'target_period_ns': PERIOD}, indent=2))
    cellpath = ROOT / 'validation/results/hardware_frontend_v2/nangate_cells.v'
    records = []
    for alpha, k in CASES:
        out = BASE / f'a{alpha}_k{k}'
        out.mkdir(exist_ok=True)
        record_path = out / 'record.json'
        if record_path.exists():
            record = json.loads(record_path.read_text())
            assert record['source_sha256'] == sources and record['status'] in ['logic_completed', 'completed']
            records.append(record)
            continue
        record = {'alpha': alpha, 'k': k, 'rows': ROWS, 'started_unix': time.time(), 'source_sha256': sources,
                  'launch_sha256': sha(launch), 'liberty_sha256': sha(LIB), 'target_period_ns': PERIOD,
                  'hardfloat_manifest_sha256': sha(VENDOR.parent.parent / 'manifest.json')}
        try:
            cycles = write_vectors(out / 'vectors.txt', alpha, ROWS, k)
            record.update(vector_sha256=sha(out / 'vectors.txt'), cycles=cycles, checked_outputs=cycles * ROWS)
            message = f'PASS alpha={alpha} rows={ROWS} cycles={cycles} outputs={cycles * ROWS}'
            print('BROADCAST RTL', alpha, flush=True)
            run(['iverilog', '-g2012', '-s', 'tb', f'-Ptb.ALPHA={alpha}', f'-Ptb.ROWS={ROWS}', f'-Ptb.K={k}',
                 '-I', VENDOR, '-I', VENDOR / 'RISCV', '-o', out / 'rtl.vvp', *IP, PE, RTL, TB], out / 'rtl_compile.log')
            run(['vvp', out / 'rtl.vvp', '+vectors=' + str(out / 'vectors.txt')], out / 'rtl_sim.log', timeout=1200)
            assert message in (out / 'rtl_sim.log').read_text()
            record['rtl_simulation'] = 'passed'
            script = f'''read_verilog -sv -I{VENDOR} -I{VENDOR}/RISCV {' '.join(map(str, IP))} {PE} {RTL}
chparam -set ALPHA {alpha} -set ROWS {ROWS} -set K {k} fp16_shared_selection
hierarchy -check -top fp16_shared_selection
synth -top fp16_shared_selection -flatten
dfflibmap -liberty {LIB}
abc -liberty {LIB} -D 10000
read_liberty -lib {LIB}
clean
check -assert
tee -o {out}/synth_stat.json stat -json -liberty {LIB}
write_verilog -noattr -noexpr {out}/mapped.v
'''
            (out / 'synth.ys').write_text(script)
            print('BROADCAST SYNTH', alpha, flush=True)
            run(['yosys', '-s', out / 'synth.ys'], out / 'synth.log', timeout=1800)
            stat = json.loads((out / 'synth_stat.json').read_text())['modules']['\\fp16_shared_selection']
            expected_flops = 16 * alpha + ROWS * 80 + ((ROWS + k - 1) // k) * (alpha - 1).bit_length()
            flops = sum(n for name, n in stat['num_cells_by_type'].items() if name.startswith('DFF'))
            assert flops == expected_flops, (flops, expected_flops)
            record.update(synthesis=stat, expected_flops=expected_flops, shared_activation_bank_verified=True)
            (out / 'tb_gate.sv').write_text(TB.read_text().replace(
                'fp16_shared_selection #(.ALPHA(ALPHA),.ROWS(ROWS),.K(K)) dut(.*);', 'fp16_shared_selection dut(.*);'))
            print('BROADCAST GATE', alpha, flush=True)
            run(['verilator', '--binary', '--timing', '--top-module', 'tb', '-Wno-fatal', '-j', '1',
                 f'-GALPHA={alpha}', f'-GROWS={ROWS}', f'-GK={k}', '--Mdir', out / 'verilator_obj',
                 out / 'mapped.v', cellpath, out / 'tb_gate.sv'], out / 'gate_compile.log', timeout=1800)
            run([out / 'verilator_obj/Vtb', '+vectors=' + str(out / 'vectors.txt')], out / 'gate_sim.log', timeout=600)
            assert message in (out / 'gate_sim.log').read_text()
            record.update(mapped_simulation='passed', status='logic_completed')
        except Exception as error:
            record.update(status='failed', error=repr(error))
            record_path.write_text(json.dumps(record, indent=2))
            raise
        record_path.write_text(json.dumps(record, indent=2))
        records.append(record)
        print('BROADCAST LOGIC DONE', alpha, stat['area'], flush=True)
    # Same rectangle as the original six measured cases, including their
    # largest design. The control cannot pick a favorable independent shape.
    reference_base = ROOT / 'validation/results/shared_selection_hw'
    while True:
        reference = [json.loads(p.read_text()) for p in reference_base.glob('*/record.json')]
        if any('failed' in r['status'] for r in reference):
            raise RuntimeError('Original hardware requires failure review')
        if len(reference) == 6 and all(r['status'] == 'completed' for r in reference):
            break
        time.sleep(15)
    shapes = {(r['physical']['die_width_um'], r['physical']['die_height_um']) for r in reference}
    assert len(shapes) == 1
    width, height = next(iter(shapes))
    flow = (ROOT / 'hardware/frontend_flow.tcl').read_text()
    flow = flow.replace('set root [file normalize [file join [file dirname [info script]] ..]]', 'set root $::env(CC_HW_ROOT)')
    flow = flow.replace('set side $::env(CC_HW_SIDE)', 'set width $::env(CC_HW_WIDTH)\nset height $::env(CC_HW_HEIGHT)')
    flow = flow.replace('link_design cc_frontend', 'link_design fp16_shared_selection')
    flow = flow.replace('-period 5.0', '-period 10.0')
    flow = flow.replace('"0 0 $side $side"', '"0 0 $width $height"')
    flow = flow.replace('"2 2 [expr {$side-2}] [expr {$side-2}]"', '"2 2 [expr {$width-2}] [expr {$height-2}]"')
    flow = flow.replace('\\"clock_period_ns\\":5.0', '\\"clock_period_ns\\":10.0')
    flow = flow.replace('\\"die_side_um\\":$side', '\\"die_width_um\\":$width,\\"die_height_um\\":$height')
    assert '$side' not in flow and '-period 5.0' not in flow
    flow_path = BASE / 'physical_flow.tcl'
    flow_path.write_text(flow)
    for record in records:
        if record['status'] == 'completed':
            continue
        out = BASE / f"a{record['alpha']}_k{record['k']}"
        env = {**os.environ, 'CC_HW_OUT': str(out), 'CC_HW_WIDTH': str(width),
               'CC_HW_HEIGHT': str(height), 'CC_HW_ROOT': str(ROOT)}
        print('BROADCAST PHYSICAL', record['alpha'], width, height, flush=True)
        try:
            run(['openroad', '-exit', flow_path], out / 'openroad.log', env=env, timeout=1800)
            record['physical'] = json.loads((out / 'physical_metrics.json').read_text())
            assert record['physical']['clock_period_ns'] == PERIOD
            record.update(physical_flow_sha256=sha(flow_path), status='completed', finished_unix=time.time())
        except Exception as error:
            record.update(status='physical_failed', error=repr(error))
            (out / 'record.json').write_text(json.dumps(record, indent=2))
            raise
        (out / 'record.json').write_text(json.dumps(record, indent=2))
        print('BROADCAST DONE', record['alpha'], record['physical'], flush=True)


if __name__ == '__main__':
    main()
