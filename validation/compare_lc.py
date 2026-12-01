"""Summarise lc_development.jsonl: LC vs CC per seed/budget, paired window bootstrap, +10% gate."""
import json, math
from pathlib import Path
import numpy as np

LEDGER = Path(__file__).resolve().parent / 'results/lc_development.jsonl'


def ratio_ci(a, b, reps=10000, seed=0):
    a, b = np.asarray(a), np.asarray(b); rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (reps, len(a)))
    r = np.exp(a[idx].mean(1) - b[idx].mean(1))
    return float(np.exp(a.mean() - b.mean())), float(np.quantile(r, .025)), float(np.quantile(r, .975))


def main():
    rows = [json.loads(l) for l in LEDGER.read_text().splitlines()]
    rows = {(r['config']['packing'], r['config']['rho'], r['config']['seed'], r['config'].get('allocation')): r
            for r in rows if r.get('status') == 'completed' and 'c_method' not in r['config']}  # default c only
    dense = next((r for k, r in rows.items() if k[0] == 'dense'), None)
    if dense is None:
        print('Run  python validation/run_lc.py --packing dense --seed 0  first'); return
    for ds in ['validation', 'c4_heldout']:
        d = dense[ds]['ppl']; print(f'\n{ds}: dense PPL {d:.3f}   (+10% gate = {1.1 * d:.3f})')
        keys = sorted({(k[1], k[2], k[3]) for k in rows if k[0] in ('cc', 'lc')}, key=lambda k: (-k[0], k[1]))
        for rho, seed, alloc in keys:
            cc, lc = rows.get(('cc', rho, seed, alloc)), rows.get(('lc', rho, seed, alloc))
            line = f'  rho={rho:<6} seed={seed} {alloc:9s}'
            if cc: line += f'  CC {cc[ds]["ppl"]:7.3f} ({"pass" if cc[ds]["ppl"] <= 1.1 * d else "FAIL"})'
            if lc: line += f'  LC {lc[ds]["ppl"]:7.3f} ({"pass" if lc[ds]["ppl"] <= 1.1 * d else "FAIL"})'
            if cc and lc:
                r, lo, hi = ratio_ci(lc[ds]['window_nll'], cc[ds]['window_nll'])
                line += f'   LC/CC {r:.4f} [{lo:.4f}, {hi:.4f}]'
            print(line)


if __name__ == '__main__':
    main()
