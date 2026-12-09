"""OPT-350M: LC (lc350_development.jsonl) vs CC and dense from the existing 350M ledgers."""
import json, sys
from pathlib import Path
from compare_lc import ratio_ci

R = Path(__file__).resolve().parent / 'results'


def load(name):
    p = R / name
    return [json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []


def main():
    cc, dense = {}, None
    for name in ['opt350_phase4.jsonl', 'opt350_refined.jsonl']:
        for r in load(name):
            if r.get('status') != 'completed': continue
            c = r['config']
            if c['recipe'] == 'dense': dense = r
            if c['recipe'] == 'cc_sensitive': cc[(c['rho'], c['seed'])] = r
    lc = {(r['config']['rho'], r['config']['seed']): r for r in load('lc350_development.jsonl')
          if r.get('status') == 'completed' and 'c_method' not in r['config']}
    if dense is None:
        sys.exit('No dense OPT-350M record: python validation/run_opt350.py --recipe dense')
    have_nll = all('window_nll' in r[ds] for r in [dense, *cc.values(), *lc.values()] for ds in ['validation', 'c4_heldout'])
    for ds in ['validation', 'c4_heldout']:
        d = dense[ds]['ppl']; print(f'\n{ds}: dense PPL {d:.3f}   (+10% gate = {1.1 * d:.3f})')
        for rho, seed in sorted(set(cc) | set(lc), key=lambda k: (-k[0], k[1])):
            a, b = cc.get((rho, seed)), lc.get((rho, seed))
            line = f'  rho={rho:<6} seed={seed}'
            if a: line += f'  CC {a[ds]["ppl"]:7.3f} ({"pass" if a[ds]["ppl"] <= 1.1 * d else "FAIL"})'
            if b: line += f'  LC {b[ds]["ppl"]:7.3f} ({"pass" if b[ds]["ppl"] <= 1.1 * d else "FAIL"})'
            if a and b and have_nll:
                r, lo, hi = ratio_ci(b[ds]['window_nll'], a[ds]['window_nll']); line += f'   LC/CC {r:.4f} [{lo:.4f}, {hi:.4f}]'
            print(line)


if __name__ == '__main__':
    main()
