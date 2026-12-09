"""Compare ways of choosing the LC scale c (grid size, refine, alternate) at one budget and seed.

Rows come from validation/results/lc_development.jsonl. The default LC run (41-point grid, no
c_method key in its config) is the reference; ratios use a paired bootstrap over evaluation windows.
  python validation/compare_c.py --rho 0.75 --seed 0
"""
import argparse, json
from pathlib import Path
from compare_lc import ratio_ci

LEDGER = Path(__file__).resolve().parent / 'results/lc_development.jsonl'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--rho', type=float, default=.75); ap.add_argument('--seed', type=int, default=0)
    args = ap.parse_args()
    rows = [json.loads(l) for l in LEDGER.read_text().splitlines()]
    runs = {}
    for r in rows:
        c = r['config']
        if r.get('status') != 'completed' or c['packing'] != 'lc' or c['rho'] != args.rho or c['seed'] != args.seed:
            continue
        label = f"{c.get('c_method', 'grid')}{c.get('grid_points', 41) if c.get('c_method', 'grid') == 'grid' else ''}"
        runs[label] = r
    if 'grid41' not in runs:
        print('Missing the default LC run: python validation/run_lc.py --packing lc --rho', args.rho, '--seed', args.seed); return
    ref = runs['grid41']
    print(f'rho={args.rho} seed={args.seed}; reference = 41-point grid')
    print(f"{'c method':10s} {'proxy err':>10s} {'c time s':>9s} {'WikiText':>9s} {'C4':>8s}   {'WikiText / grid41 [95% CI]':28s} {'C4 / grid41 [95% CI]'}")
    order = ['grid11', 'grid21', 'grid41', 'grid81', 'refine', 'alternate']
    for label in sorted(runs, key=lambda k: order.index(k) if k in order else 99):
        r = runs[label]; s = r.get('c_selection_summary', {})
        proxy = s['proxy_final'] / s['proxy_select'] if s else float('nan')
        cells = []
        for ds in ['validation', 'c4_heldout']:
            v, lo, hi = ratio_ci(r[ds]['window_nll'], ref[ds]['window_nll'])
            cells.append(f'{v:.4f} [{lo:.4f}, {hi:.4f}]')
        print(f"{label:10s} {proxy:10.4f} {s.get('seconds', float('nan')):9.1f} {r['validation']['ppl']:9.3f} {r['c4_heldout']['ppl']:8.3f}   {cells[0]:28s} {cells[1]}")


if __name__ == '__main__':
    main()
