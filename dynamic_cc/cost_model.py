"""Hardware cost model for dynamic vs static column combining (first-order).

Per decoder layer GEMMs: q,k,v,o (K=d, N=d), fc1 (K=d, N=F), fc2 (K=F, N=d).
Weight-stationary R x C array; the input dim K maps to array rows (lines), so
column combining shrinks K. Cycles use the SCALE-Sim WS analytic form
    (2R + C + T - 2) * ceil(K'/R) * ceil(N/C)
with T tokens streamed per weight fold (T=2048 prefill; T=1 decode). Dynamic CC cells hold alpha
weights, so the weight-fill term becomes alpha*R (decode, T=1, is fill-bound: no gain there).
For dynamic CC with conflicts *serialized* instead of dropped, each (token, tile)
needs max_k cycles, so a tile fold streams T*(1+e) cycles, e measured on WikiText-2.

Per-cell area anchor (team repo, validation/FP_MAC_REPORT.md, Nangate45):
  plain FP16xFP16+FP32 PE 4953.98 um^2; alpha-input selector +4.11/+8.25/+19.38 %
  for alpha 2/4/8 (static CC selects among alpha *inputs*).
Dynamic CC selects among alpha *stored weights* with a tag, so we charge the same
selector plus (alpha-1) extra 16-bit weight registers (Nangate45 DFF_X1 4.522 um^2
each -> 72.4 um^2 = 1.46 % of the PE per extra weight). This is an estimate, not
a synthesized cell.
"""
import json
import math
import sys
from pathlib import Path

PE = 4953.984
SEL = {1: 0.0, 2: .0411, 4: .0825, 8: .1938}
REG = 16 * 4.522 / PE
USE_POST = True
MODELS = {'opt-125m': (768, 3072, 12), 'opt-1.3b': (2048, 8192, 24), 'opt-6.7b': (4096, 16384, 32)}


# Measured (validation/results/dyn_hw/summary.json): Yosys 0.33 + Nangate45 mapped area of the team's static
# PE and the new dynamic PE (same HardFloat FMA, same register boundary), relative to the alpha=1 PE (4793.32 um^2),
# plus the edge selector (one per array line, shared by the R columns of that line).
import json as _json
from pathlib import Path as _Path
_S = _Path(__file__).resolve().parents[1] / 'validation/results/dyn_hw/summary.json'
MEAS = {}
if _S.exists():
    for _r in _json.loads(_S.read_text()):
        MEAS[_r['name']] = _r.get('post_repair_area_vs_static_a1', _r['mapped_area_vs_static_a1']) if USE_POST else _r['mapped_area_vs_static_a1']
EDGE_RULE = 'r1'   # cheap |x| rule by default; set 'r0' for the exact |x|*||w|| rule


def cell_area(kind, a, R=128):
    if kind == 'dense':
        return 1.0
    if MEAS:
        if kind == 'dyn':
            return MEAS[f'dynamic_a{a}'] + MEAS[f'edge_{EDGE_RULE}_a{a}'] / R
        if kind == 'static':
            return MEAS[f'static_a{a}']
        if kind == 'nm24':
            return MEAS['static_a4']   # packed 2:4 cell picks 1 of 4 inputs, same selector width as alpha=4
    if kind == 'dyn':
        return 1 + SEL[a] + (a - 1) * REG
    if kind == 'static':
        return 1 + SEL[a]
    if kind == 'nm24':
        return 1 + SEL[4]
    raise ValueError(kind)


def parse(cfg):
    """-> (fc2 kind, alpha, attention projections paired)"""
    if cfg == 'dense':
        return 'dense', 1, []
    if cfg == 'nm24':
        return 'nm24', 2, []
    if cfg.startswith('full'):
        b, m = cfg[4:].split('-')
        return ('dyn' if m == 'dyn' else 'static'), (4 if b == '62' else 8), (['q', 'k', 'o'] if b == '62' else ['q', 'k', 'v', 'o'])
    kind = 'dyn' if cfg.startswith('dyn') else 'static'
    return kind, int(cfg.split('-a')[-1]), []


def cycles(K, N, R, C, T, wpc=1):
    """SCALE-Sim WS fold cost; the 2R term is R cycles to shift weights in + R of skew.
    Dynamic CC cells hold wpc=alpha weights, so filling a fold takes wpc*R cycles."""
    return (wpc * R + R + C + T - 2) * math.ceil(K / R) * math.ceil(N / C)


def model_cost(model, cfg, R, T, e=0.0):
    d, Fd, L = MODELS[model]
    kind, a, pairs = parse(cfg)
    tot = dict(cycles=0.0, area=0.0, cells=0.0, weights=0.0)
    for name, K, N in [('q', d, d), ('k', d, d), ('v', d, d), ('o', d, d), ('fc1', d, Fd), ('fc2', Fd, d)]:
        if name == 'fc2' and kind != 'dense':
            Kp = Fd // a
            ca = cell_area(kind, a, R)
            w = K * N if kind == 'dyn' else K * N / a
            Tt = T * (1 + e) if kind == 'dyn' else T
            wpc = a if kind == 'dyn' else 1
        elif name in pairs:
            Kp, ca, w, Tt, wpc = K // 2, cell_area('static', 2, R), K * N / 2, T, 1
        else:
            Kp, ca, w, Tt, wpc = K, 1.0, K * N, T, 1
        tot['cycles'] += cycles(Kp, N, R, R, Tt, wpc)
        tot['cells'] += Kp * N
        tot['area'] += Kp * N * ca
        tot['weights'] += w
    return {k: v * L for k, v in tot.items()}


def table(rows, model):
    """rows: result dicts (kind=='ppl') for one model; returns cost rows relative to dense."""
    out = []
    for R in (128, 32):
        for T in (2048, 1):
            base = model_cost(model, 'dense', R, T)
            for r in rows:
                c = r['config']
                e = r.get(f'tile{R}_serialize_extra_cycle_fraction', 0.0) if parse(c)[0] == 'dyn' else 0.0
                drop = model_cost(model, c, R, T)
                ser = model_cost(model, c, R, T, e)
                out.append(dict(model=model, config=c, R=R, T=T,
                                cells=drop['cells'] / base['cells'], area=drop['area'] / base['area'],
                                stored_weights=drop['weights'] / base['weights'],
                                speedup_drop=base['cycles'] / drop['cycles'],
                                speedup_serialize=base['cycles'] / ser['cycles'], e=e))
    return out


if __name__ == '__main__':
    rows = []
    for f in sys.argv[1:]:
        rs = [json.loads(l) for l in Path(f).read_text().splitlines()]
        rs = [r for r in rs if r.get('kind') == 'ppl']
        model = rs[0]['model'].split('/')[-1]
        seen = {}
        for r in rs:
            seen.setdefault(r['config'], r)
        rows += table(list(seen.values()), model)
    for r in rows:
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}))
