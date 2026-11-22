"""Validate + synthesize + place/route the dynamic-CC cell and edge selectors with the team's flow.

Same tools/versions as validation/results/fp_mac: Yosys 0.33, Icarus 12, Verilator 5.020 (Ubuntu 24.04
container `cc-yosys:24.04`), OpenROAD from the official ORFS image, pinned Nangate45 and HardFloat-1.
The team's static PE (fp16_fma_pe.sv) is re-run under the same OpenROAD build so all physical numbers
come from one tool version. Usage (macOS host with Docker):  python hardware/run_dyn_hw.py [stage]
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fma_vectors import write_vectors as fma_vectors  # noqa: E402
from edge_vectors import write_vectors as edge_vectors  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
W = '/w'                                     # ROOT inside the containers
BASE = ROOT / 'validation/results/dyn_hw'
VEND = '.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
LIB = '.cache/proposalc/hardware/nangate45/lib/NangateOpenCellLibrary_typical.lib'
CELLS = 'validation/results/hardware_frontend_v2/nangate_cells.v'
IP = [f'{VEND}/{n}' for n in ['HardFloat_primitives.v', 'HardFloat_rawFN.v', 'isSigNaNRecFN.v', 'fNToRecFN.v',
                               'recFNToFN.v', 'recFNToRecFN.v', 'mulAddRecFN.v', 'mulRecFN.v',
                               'RISCV/HardFloat_specialize.v']]
YOSYS_IMG = 'cc-yosys:24.04'
OR_IMG = 'openroad/orfs:latest'

DESIGNS = []
for a in (1, 2, 4, 8):
    DESIGNS.append(dict(name=f'static_a{a}', top='fp16_fma_pe', rtl='hardware/fp16_fma_pe.sv', tb='hardware/tb_fp16_fma_pe.sv',
                        params={'ALPHA': a}, family='pe', vec=('fma', a)))
for a in (2, 4, 8):
    DESIGNS.append(dict(name=f'dynamic_a{a}', top='fp16_dyn_pe', rtl='hardware/fp16_dyn_pe.sv', tb='hardware/tb_fp16_dyn_pe.sv',
                        params={'ALPHA': a}, family='pe', vec=('fma', a)))
for a in (2, 4, 8):
    for rule in (0, 1):
        DESIGNS.append(dict(name=f'edge_r{rule}_a{a}', top='edge_select', rtl='hardware/edge_select.sv', tb='hardware/tb_edge_select.sv',
                            params={'ALPHA': a, 'RULE': rule}, family='edge', vec=('edge', a, rule)))


def docker(img, cmd, log, timeout=3600, platform=None, extra=()):
    args = ['docker', 'run', '--rm', '-v', f'{ROOT}:{W}', '-w', W, *extra]
    if platform:
        args += ['--platform', platform]
    args += [img, 'bash', '-lc', cmd]
    with open(log, 'w') as f:
        p = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'exit {p.returncode}: see {log}')


def c(path):                                  # host path -> container path
    return f'{W}/{Path(path).resolve().relative_to(ROOT)}' if Path(path).is_absolute() else f'{W}/{path}'


def logic(d):
    out = BASE / d['name']
    out.mkdir(parents=True, exist_ok=True)
    rec_path = out / 'record.json'
    if rec_path.exists() and json.loads(rec_path.read_text()).get('status') in ('logic_completed', 'completed'):
        return json.loads(rec_path.read_text())
    rec = dict(name=d['name'], top=d['top'], params=d['params'], family=d['family'], started_unix=time.time())
    vec = out / 'vectors.txt'
    rec['vector_count'] = fma_vectors(vec, d['vec'][1]) if d['vec'][0] == 'fma' else edge_vectors(vec, d['vec'][1], d['vec'][2])
    gparams = ' '.join(f'-Ptb.{k}={v}' for k, v in d['params'].items())
    ip = ' '.join(IP)
    docker(YOSYS_IMG, f'iverilog -g2012 -s tb {gparams} -I {VEND} -I {VEND}/RISCV -o {c(out)}/rtl.vvp {ip} {d["rtl"]} {d["tb"]} && '
                      f'vvp {c(out)}/rtl.vvp +vectors={c(vec)}', out / 'rtl_sim.log')
    assert f'vectors={rec["vector_count"]}' in (out / 'rtl_sim.log').read_text(), 'RTL simulation failed'
    rec['rtl_simulation'] = 'passed'
    chp = '\n'.join(f'chparam -set {k} {v} {d["top"]}' for k, v in d['params'].items())
    (out / 'synth.ys').write_text(f'''read_verilog -sv -I{W}/{VEND} -I{W}/{VEND}/RISCV {' '.join(W + '/' + p for p in IP)} {W}/{d["rtl"]}
{chp}
hierarchy -check -top {d["top"]}
synth -top {d["top"]} -flatten
dfflibmap -liberty {W}/{LIB}
abc -liberty {W}/{LIB} -D 5000
read_liberty -lib {W}/{LIB}
clean
check -assert
tee -o {c(out)}/synth_stat.json stat -json -liberty {W}/{LIB}
write_verilog -noattr -noexpr {c(out)}/mapped.v
''')
    docker(YOSYS_IMG, f'yosys -s {c(out)}/synth.ys', out / 'synth.log')
    stat = json.loads((out / 'synth_stat.json').read_text())['modules']['\\' + d['top']]
    rec['synthesis'] = dict(area=stat['area'], num_cells=stat['num_cells'],
                            flops=sum(n for k, n in stat['num_cells_by_type'].items() if k.startswith('DFF')))
    # gate-level check of the mapped netlist with the team's Nangate cell models
    tb = (ROOT / d['tb']).read_text()
    inst = {'fp16_fma_pe': 'fp16_fma_pe #(.ALPHA(ALPHA)) dut(.*);', 'fp16_dyn_pe': 'fp16_dyn_pe #(.ALPHA(ALPHA)) dut(.*);',
            'edge_select': 'edge_select #(.ALPHA(ALPHA),.RULE(RULE)) dut(.*);'}[d['top']]
    assert inst in tb
    (out / 'tb_gate.sv').write_text(tb.replace(inst, f'{d["top"]} dut(.*);'))
    gp = ' '.join(f'-G{k}={v}' for k, v in d['params'].items())
    docker(YOSYS_IMG, f'verilator --binary --timing --top-module tb -Wno-fatal -j 4 {gp} --Mdir {c(out)}/vobj '
                      f'{c(out)}/mapped.v {CELLS} {c(out)}/tb_gate.sv && {c(out)}/vobj/Vtb +vectors={c(vec)}', out / 'gate_sim.log', timeout=5400)
    assert f'vectors={rec["vector_count"]}' in (out / 'gate_sim.log').read_text(), 'gate simulation failed'
    rec['mapped_simulation'] = 'passed'
    rec['status'] = 'logic_completed'
    rec_path.write_text(json.dumps(rec, indent=2))
    print('LOGIC', d['name'], rec['synthesis'], flush=True)
    return rec


def physical(recs):
    flow = (ROOT / 'hardware/frontend_flow.tcl').read_text()
    flow = flow.replace('set root [file normalize [file join [file dirname [info script]] ..]]', 'set root $::env(CC_HW_ROOT)')
    flow = flow.replace('link_design cc_frontend', 'link_design $::env(CC_HW_TOP)')
    (BASE / 'physical_flow.tcl').write_text(flow)
    sides = {}
    for fam in ('pe', 'edge'):
        areas = [r['synthesis']['area'] for r in recs if r['family'] == fam]
        if areas:
            sides[fam] = math.ceil(math.sqrt(max(areas) / .25) + 12)
    from concurrent.futures import ThreadPoolExecutor

    def one(r):
        if r.get('status') == 'completed':
            return
        out = BASE / r['name']
        side = sides[r['family']]
        env = f'CC_HW_OUT={c(out)} CC_HW_SIDE={side} CC_HW_ROOT={W} CC_HW_TOP={r["top"]}'
        # Native arm64 OpenROAD 26Q3 from nixpkgs (the x86 ORFS image needs AVX, unavailable under Rosetta on
        # macOS 14). The team used 26Q2; the static PE is re-run here so every physical number shares one build.
        orb = '/nix/store/2k1kzkb4w6k69clg3gkbh0hc72xsn3f6-openroad-26Q3/bin/openroad'
        cmd = f'{env} {orb} -exit {W}/validation/results/dyn_hw/physical_flow.tcl'
        print('PHYSICAL', r['name'], 'die', side, flush=True)
        docker('nixos/nix:latest', cmd, out / 'openroad.log', timeout=7200, extra=('-v', 'nixstore:/nix'))
        r['physical'] = json.loads((out / 'physical_metrics.json').read_text())
        r['physical']['die_side_um'] = side
        r['status'] = 'completed'
        r['finished_unix'] = time.time()
        (out / 'record.json').write_text(json.dumps(r, indent=2))
        print('PHYSICAL DONE', r['name'], r['physical'], flush=True)

    with ThreadPoolExecutor(max_workers=int(__import__('os').environ.get('HW_JOBS', 5))) as ex:
        for f in [ex.submit(one, r) for r in recs]:
            try:
                f.result()
            except Exception as e:
                print('PHYSICAL FAILED', e, flush=True)


def summary(recs):
    rows = []
    base = {r['family']: r for r in recs if r['name'] in ('static_a1',)}
    for r in recs:
        row = dict(name=r['name'], top=r['top'], params=r['params'], flops=r['synthesis']['flops'],
                   mapped_area_um2=r['synthesis']['area'], cells=r['synthesis']['num_cells'],
                   rtl_sim=r.get('rtl_simulation'), gate_sim=r.get('mapped_simulation'), vectors=r['vector_count'])
        if 'physical' in r:
            p = r['physical']
            row.update(post_repair_area_um2=p['cell_area_um2'], worst_slack_ns=p['worst_slack_ns'],
                       register_slack_ns=p['register_slack_ns'])
            try:
                row['register_period_requirement_ns'] = round(5.0 - float(p['register_slack_ns']), 4)
            except ValueError:
                pass
        rows.append(row)
    if 'pe' in base:
        a1 = next(x for x in rows if x['name'] == 'static_a1')
        for x in rows:
            x['mapped_area_vs_static_a1'] = x['mapped_area_um2'] / a1['mapped_area_um2']
            if 'post_repair_area_um2' in x and 'post_repair_area_um2' in a1:
                x['post_repair_area_vs_static_a1'] = x['post_repair_area_um2'] / a1['post_repair_area_um2']
    (BASE / 'summary.json').write_text(json.dumps(rows, indent=2))
    for x in rows:
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()}))


if __name__ == '__main__':
    stage = sys.argv[1] if len(sys.argv) > 1 else 'all'
    only = sys.argv[2].split(',') if len(sys.argv) > 2 else None
    BASE.mkdir(parents=True, exist_ok=True)
    ds = [d for d in DESIGNS if not only or d['name'] in only]
    recs = [logic(d) for d in ds]
    if stage in ('all', 'physical'):
        physical(recs)
    summary(recs)
