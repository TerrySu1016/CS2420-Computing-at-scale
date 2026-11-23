"""Cycle-level RTL simulation of a dynamic-CC systolic array (fp16_dyn_array.sv) on real data.

run_array(): writes the grouped weights/activations, builds the Verilator model once per shape
(in the team's cc-yosys:24.04 container, Verilator 5.020), runs the whole layer tile by tile and
returns the FP32 outputs plus the cycle counts the testbench measured.
oracle(): independent numpy model of the same hardware: cheap edge rule (largest |x|, ties to the
lower index, idle line sends 0) and the FP32 fused multiply-add chain in the array's order.
FP16 x FP16 products are exact in FP32, so fp32(s + x*w) equals the cell's single-rounding FMA.
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
W = '/w'
VEND = '.cache/proposalc/hardware/hardfloat/HardFloat-1/source'
IP = [f'{VEND}/{n}' for n in ['HardFloat_primitives.v', 'HardFloat_rawFN.v', 'isSigNaNRecFN.v', 'fNToRecFN.v',
                               'recFNToFN.v', 'recFNToRecFN.v', 'mulAddRecFN.v', 'mulRecFN.v',
                               'RISCV/HardFloat_specialize.v']]
WORK = ROOT / 'validation/results/dyn_array'


def docker(cmd, log):
    args = ['docker', 'run', '--rm', '-v', f'{ROOT}:{W}', '-w', W, 'cc-yosys:24.04', 'bash', '-lc', cmd]
    with open(log, 'w') as f:
        p = subprocess.run(args, stdout=f, stderr=subprocess.STDOUT)
    if p.returncode:
        raise RuntimeError(f'exit {p.returncode}: see {log}')
    return Path(log).read_text()


def build(alpha, rows, cols, rule=1):
    """Verilator 5.020 model of fp16_dyn_array driven by the C++ harness sim_dyn_array.cpp."""
    tag = f'cpp_a{alpha}_r{rows}_c{cols}_rule{rule}'
    d = WORK / 'build' / tag
    exe = d / 'Vfp16_dyn_array'
    if exe.exists():
        return exe
    d.mkdir(parents=True, exist_ok=True)
    gp = f'-GALPHA={alpha} -GROWS={rows} -GCOLS={cols} -GRULE={rule}'
    rel = d.relative_to(ROOT)
    docker(f'verilator --cc --exe --build --top-module fp16_dyn_array -Wno-fatal -O3 --x-assign fast --x-initial fast '
           f'-j 4 -CFLAGS "-O2 -DALPHA={alpha} -DROWS={rows} -DCOLS={cols}" {gp} -I{VEND} -I{VEND}/RISCV --Mdir {rel} '
           f'{" ".join(IP)} hardware/edge_select.sv hardware/fp16_dyn_array.sv {W}/hardware/sim_dyn_array.cpp',
           d / 'build.log')
    return exe


def _hex16(a, path):
    np.savetxt(path, a.reshape(-1).view(np.uint16), fmt='%04x')


def run_array(Wg, Xg, rows=16, cols=16, rule=1, name='run'):
    """Wg [NOUT, NG, alpha] float16, Xg [NG, alpha, T] float16 -> (Y [NOUT, T] float32, info)."""
    nout, ng, alpha = Wg.shape
    T = Xg.shape[2]
    exe = build(alpha, rows, cols, rule)
    run = WORK / 'runs' / name
    run.mkdir(parents=True, exist_ok=True)
    _hex16(np.ascontiguousarray(Wg, dtype=np.float16), run / 'w.hex')
    _hex16(np.ascontiguousarray(Xg, dtype=np.float16), run / 'x.hex')
    rr = run.relative_to(ROOT)
    out = docker(f'{exe.relative_to(ROOT)} {rr}/w.hex {rr}/x.hex {rr}/y.hex {nout} {ng} {T}', run / 'sim.log')
    m = re.search(r'tiles=(\d+) load_cycles=(\d+) stream_cycles=(\d+) total_cycles=(\d+)', out)
    info = dict(tiles=int(m[1]), load_cycles=int(m[2]), stream_cycles=int(m[3]), total_cycles=int(m[4]))
    y = np.array([int(s, 16) for s in (run / 'y.hex').read_text().split()], dtype=np.uint32).view(np.float32)
    return y.reshape(nout, T), info


def select_cheap(Xg):
    """Edge rule RULE=1 on FP16 words: returns (word [NG,T] float16, tag [NG,T])."""
    bits = Xg.view(np.uint16)
    mag = (bits & 0x7FFF).astype(np.int32)
    key = ((mag != 0).astype(np.int32) << 15) | mag
    tag = key.argmax(1)                                      # first maximum = lower index on ties
    word = np.take_along_axis(Xg, tag[:, None, :], 1)[:, 0, :]
    word = np.where(np.take_along_axis(key, tag[:, None, :], 1)[:, 0, :] >= 0x8000, word, np.float16(0))
    return word, tag


def oracle(Wg, Xg):
    nout, ng, alpha = Wg.shape
    if alpha == 1:
        word, tag = Xg[:, 0, :], np.zeros(Xg[:, 0, :].shape, dtype=np.int64)
    else:
        word, tag = select_cheap(Xg)
    T = Xg.shape[2]
    s = np.zeros((nout, T), dtype=np.float32)
    w32 = Wg.astype(np.float32)
    x32 = word.astype(np.float32)
    for g in range(ng):
        wsel = np.take_along_axis(w32[:, g, :], np.broadcast_to(tag[g][None, :], (nout, T)), 1) if alpha > 1 \
            else np.broadcast_to(w32[:, g, 0][:, None], (nout, T))
        s = s + wsel * x32[g][None, :]          # product exact in FP32; one FP32 rounding per add
    return s


def cycle_formula(alpha, rows, cols, nout, ng, T):
    """Cycles of this testbench's schedule: per tile ALPHA*ROWS fill + (T + ROWS + COLS + edge) stream."""
    tiles = (nout // rows) * (ng // cols)
    return tiles * (alpha * rows + T + rows + cols + (2 if alpha > 1 else 0))


if __name__ == '__main__':   # random self-test with special values
    rng = np.random.default_rng(0)
    R, C = (int(v) for v in (sys.argv[1:3] if len(sys.argv) > 2 else (16, 16)))
    for alpha in (1, 4):
        nout, ng, T = 2 * R, 2 * C, 24
        Wg = rng.standard_normal((nout, ng, alpha)).astype(np.float16)
        X = np.maximum(rng.standard_normal((ng, alpha, T)), 0) * (rng.random((ng, alpha, T)) < .3)
        X = X.astype(np.float16)
        X[0, :, 0] = np.float16(0); X[1, 0, 1] = np.float16(-0.0); X[2, :, 2] = X[2, 0, 2]   # idle, -0, ties
        X[3, 0, 3] = np.float16(6e-8)                                                           # subnormal
        y, info = run_array(Wg, X, rows=R, cols=C, name=f'selftest_a{alpha}_r{R}c{C}')
        ref = oracle(Wg, X)
        bad = int((y.view(np.uint32) != ref.view(np.uint32)).sum())
        print(f'alpha={alpha}: mismatched output bits {bad}/{y.size}  cycles {info}  formula {cycle_formula(alpha, R, C, nout, ng, T)}')
        assert bad == 0
    print('SELFTEST OK')
