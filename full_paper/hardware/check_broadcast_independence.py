"""Additional directed/random selector-port check using compiled simulators.

The original integration vectors cycle selectors in a regular row pattern.
This separate test breaks that symmetry: each receiver's selector varies
independently, with distinct finite lane values and exact multiply-by-one.
Original vectors, measurements, and hashes are retained.
"""
import json
import random
import time
from pathlib import Path

from broadcast_vectors import packed
from fma_vectors import fma_bits
from run_fp_mac import ROOT, run, sha

BASE = ROOT / 'validation/results/fp_broadcast'


def vectors(path, alpha):
    rng = random.Random(2420413 + alpha)
    lines = []
    selector_bits = max(1, (alpha - 1).bit_length())
    for cycle in range(16 * alpha + 512):
        words = [0x3400 + ((cycle * 17 + lane * 101) % 5120) for lane in range(alpha)]
        if cycle < 16 * alpha:
            selectors = [0] * 16
            selectors[cycle % 16] = (cycle // 16) % alpha
        else:
            selectors = [rng.randrange(alpha) for _ in range(16)]
        expected = [fma_bits(words[s], 0x3c00, 0) for s in selectors]
        lines.append(' '.join(f'{packed(v, b):x}' for v, b in
                     [(words, 16), (selectors, selector_bits), ([0x3c00] * 16, 16), ([0] * 16, 32), (expected, 32)]))
    path.write_text('\n'.join(lines) + '\n')
    return len(lines)


def main():
    paths = [Path(__file__), ROOT / 'hardware/broadcast_vectors.py', ROOT / 'hardware/fma_vectors.py']
    sources = {str(p.relative_to(ROOT)): sha(p) for p in paths}
    for path in paths:
        out = ROOT / 'validation/source_snapshots' / (sha(path) + path.suffix)
        if not out.exists():
            out.write_bytes(path.read_bytes())
    for alpha in [1, 2, 4, 8]:
        out = BASE / f'a{alpha}'
        record_path = out / 'independence_record.json'
        if record_path.exists():
            assert json.loads(record_path.read_text())['status'] == 'completed'
            continue
        print('Waiting for compiled alpha', alpha, flush=True)
        while True:
            try:
                record = json.loads((out / 'record.json').read_text())
                if record['status'] in ['logic_completed', 'completed']:
                    break
                if record['status'] == 'failed':
                    raise RuntimeError('Inspect original logic failure first')
            except (FileNotFoundError, json.JSONDecodeError):
                pass
            time.sleep(10)
        count = vectors(out / 'independent_vectors.txt', alpha)
        expected = f'PASS alpha={alpha} rows=16 cycles={count} outputs={16 * count}'
        run(['vvp', out / 'rtl.vvp', '+vectors=' + str(out / 'independent_vectors.txt')],
            out / 'independent_rtl_sim.log', timeout=600)
        run([out / 'verilator_obj/Vtb', '+vectors=' + str(out / 'independent_vectors.txt')],
            out / 'independent_gate_sim.log', timeout=600)
        for name in ['independent_rtl_sim.log', 'independent_gate_sim.log']:
            assert expected in (out / name).read_text()
        result = {'status': 'completed', 'alpha': alpha, 'rows': 16, 'cycles': count,
                  'checked_outputs': 16 * count, 'source_sha256': sources,
                  'mapped_netlist_sha256': sha(out / 'mapped.v'),
                  'vector_sha256': sha(out / 'independent_vectors.txt'),
                  'rtl_simulation': 'passed', 'mapped_simulation': 'passed',
                  'test_scope': 'Distinct input lanes; one-receiver-at-a-time selection and independent random selectors.'}
        record_path.write_text(json.dumps(result, indent=2))
        print('INDEPENDENT SELECTORS PASS', alpha, count, flush=True)


if __name__ == '__main__':
    main()
