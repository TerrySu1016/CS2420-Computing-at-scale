"""Aggregate results/*.jsonl into tables + figures, write report HTML, print to PDF with headless Chrome."""
import json
import math
import statistics as stt
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost_model as cm  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / 'results'
OUT = HERE / 'report'
OUT.mkdir(exist_ok=True)
MODELS = ['opt-125m', 'opt-1.3b', 'opt-6.7b']
NICE = {'opt-125m': 'OPT-125M', 'opt-1.3b': 'OPT-1.3B', 'opt-6.7b': 'OPT-6.7B'}


CSV_FIELDS = ['wikitext2_val_ppl', 'cells_frac', 'stored_weights_frac', 'group_activity', 'conflict_rate_of_active_groups',
              'dropped_fraction_of_active_inputs', 'dropped_energy_fraction', 'tile128_serialize_extra_cycle_fraction',
              'tile32_serialize_extra_cycle_fraction', 'piqa/acc', 'hellaswag/acc_norm', 'arc_easy/acc_norm',
              'piqa/acc_stderr', 'hellaswag/acc_norm_stderr', 'arc_easy/acc_norm_stderr', 'wikitext2_test_ppl']


def parse_csv(text, model):
    """Compact transfer format copied out of Colab (see README)."""
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        p = line.split(',')
        if p[0] == 'M':
            rows.append({'config': 'calibration', 'seed': int(p[1]), 'kind': 'meta',
                         'fire_rate_per_layer': [float(x) for x in p[2].split()], 'model': model})
            continue
        r = {'config': p[0], 'seed': int(p[1]), 'kind': {'p': 'ppl', 'l': 'lmeval'}[p[2]], 'model': model}
        for k, v in zip(CSV_FIELDS, p[3:]):
            if v != '':
                r[k] = float(v)
        rows.append(r)
    return rows


def load():
    data = {}
    for m in MODELS:
        f = RES / f'{m}.jsonl'
        if f.exists():
            data[m] = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        elif (RES / f'{m}.csv').exists():
            data[m] = parse_csv((RES / f'{m}.csv').read_text(), f'facebook/{m}')
    return data


def agg(rows, key):
    by = defaultdict(list)
    for r in rows:
        if key in r:
            by[r['config']].append(r)
    out = {}
    for c, rs in by.items():
        v = [r[key] for r in rs]
        out[c] = dict(mean=stt.mean(v), sd=stt.stdev(v) if len(v) > 1 else 0.0, n=len(v), rows=rs)
    return out


def fmt(a, d=2):
    if a is None:
        return '—'
    return f'{a["mean"]:.{d}f}' + (f' ± {a["sd"]:.{d}f}' if a['n'] > 1 else '')


LABEL = {
    'dense': 'Dense (no compression)',
    'dyn-coact-a2': 'Dynamic CC, co-firing groups, α=2', 'dyn-coact-a4': 'Dynamic CC, co-firing groups, α=4',
    'dyn-coact-a8': 'Dynamic CC, co-firing groups, α=8',
    'dyn-contig-a2': 'Dynamic CC, fixed blocks (S2TA-style), α=2', 'dyn-contig-a4': 'Dynamic CC, fixed blocks (S2TA-style), α=4',
    'dyn-contig-a8': 'Dynamic CC, fixed blocks (S2TA-style), α=8',
    'dyn-random-a2': 'Dynamic CC, random groups, α=2', 'dyn-random-a4': 'Dynamic CC, random groups, α=4',
    'dyn-random-a8': 'Dynamic CC, random groups, α=8',
    'static-a2': 'Static CC + repair, α=2 (team method)', 'static-a4': 'Static CC + repair, α=4',
    'static-a8': 'Static CC + repair, α=8', 'nm24': '2:4 sparsity + repair',
    'full62-dyn': 'fc2 dynamic α=4 + Q/K/O static pairs', 'full62-static': 'fc2 static α=4 + Q/K/O static pairs',
    'full54-dyn': 'fc2 dynamic α=8 + Q/K/V/O static pairs', 'full54-static': 'fc2 static α=8 + Q/K/V/O static pairs',
}
FC2_ORDER = ['dense', 'dyn-coact-a2', 'static-a2', 'nm24', 'dyn-contig-a2', 'dyn-random-a2',
             'dyn-coact-a4', 'static-a4', 'dyn-contig-a4', 'dyn-random-a4',
             'dyn-coact-a8', 'static-a8', 'dyn-contig-a8', 'dyn-random-a8']


def fig_ppl_vs_cells(data):
    n = len(data)
    fig, axes = plt.subplots(1, n, figsize=(max(3.6 * n, 5.0), 3.1), squeeze=False)
    styles = [('dyn-coact', 'Dynamic CC, co-firing groups', '#1f5fbf', 'o', '-'),
              ('dyn-contig', 'Dynamic CC, fixed blocks', '#7aa6e0', 's', '--'),
              ('dyn-random', 'Dynamic CC, random groups', '#9bb7d6', '^', ':'),
              ('static', 'Static CC + repair', '#c0392b', 'D', '-')]
    for ax, (m, rows) in zip(axes[0], data.items()):
        ppl = agg([r for r in rows if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
        dense = ppl['dense']['mean']
        for pre, lab, col, mk, ls in styles:
            pts = sorted((ppl[c]['rows'][0]['cells_frac'], ppl[c]['mean'], ppl[c]['sd'])
                         for c in ppl if c.startswith(pre + '-a'))
            if pts:
                ax.errorbar([p[0] * 100 for p in pts], [p[1] for p in pts], yerr=[p[2] for p in pts],
                            color=col, marker=mk, ls=ls, lw=1.6, ms=5, capsize=2, label=lab)
        if 'nm24' in ppl:
            ax.plot([ppl['nm24']['rows'][0]['cells_frac'] * 100], [ppl['nm24']['mean']], marker='*', ms=11,
                    color='#e67e22', ls='none', label='2:4 + repair')
        ax.axhline(dense, color='#555', lw=1, ls='-')
        ax.axhline(dense * 1.1, color='#555', lw=1, ls='--')
        ax.text(0.98, dense * 1.1, '+10% gate', va='bottom', ha='right', fontsize=7, color='#555',
                transform=ax.get_yaxis_transform())
        ax.text(0.98, dense, 'dense', va='top', ha='right', fontsize=7, color='#555', transform=ax.get_yaxis_transform())
        ax.set_yscale('log')
        ticks = [t for t in [10, 12, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200] if dense * 0.8 <= t <= 300]
        ax.set_yticks(ticks)
        ax.yaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_title(NICE[m], fontsize=10)
        ax.set_xlabel('Array cells used (% of dense, all decoder linear layers)', fontsize=7.5)
        ax.invert_xaxis()
        ax.grid(alpha=.25, which='both')
        ax.tick_params(labelsize=7.5)
    axes[0][0].set_ylabel('WikiText-2 val perplexity (log)', fontsize=8)
    axes[0][0].legend(fontsize=6.5, loc='upper left')
    fig.tight_layout()
    p = OUT / 'fig_ppl_vs_cells.png'
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p.name


def fig_conflicts(data):
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7))
    gcol = {'coact': '#1f5fbf', 'contig': '#8fb3e3', 'random': '#e67e22'}
    mstyle = {'opt-125m': ('-', 'o'), 'opt-1.3b': ('--', 's'), 'opt-6.7b': (':', '^')}
    for m, rows in data.items():
        pr = [r for r in rows if r.get('kind') == 'ppl']
        ls, mk = mstyle[m]
        for grp in ['coact', 'contig', 'random']:
            xs, ys, es = [], [], []
            for a in (2, 4, 8):
                g = agg([r for r in pr if r['config'] == f'dyn-{grp}-a{a}'], 'dropped_fraction_of_active_inputs')
                e = agg([r for r in pr if r['config'] == f'dyn-{grp}-a{a}'], 'tile128_serialize_extra_cycle_fraction')
                if g:
                    xs.append(a); ys.append(100 * list(g.values())[0]['mean']); es.append(100 * list(e.values())[0]['mean'])
            if xs:
                lab = f'{NICE[m]} {"co-firing" if grp == "coact" else "random" if grp == "random" else "fixed blocks"}'
                axes[0].plot(xs, ys, marker=mk, ls=ls, color=gcol[grp], label=lab, lw=1.4, ms=4)
                axes[1].plot(xs, es, marker=mk, ls=ls, color=gcol[grp], label=lab, lw=1.4, ms=4)
    axes[0].set_ylabel('% of nonzero fc2 inputs dropped', fontsize=8)
    axes[1].set_ylabel('extra cycles if conflicts serialized\n(128-line tile, % of tokens)', fontsize=8)
    for ax in axes:
        ax.set_xscale('log', base=2); ax.set_xticks([2, 4, 8]); ax.set_xticklabels(['2', '4', '8'])
        ax.set_xlabel('group size α', fontsize=8); ax.grid(alpha=.25); ax.tick_params(labelsize=7.5)
    axes[0].legend(fontsize=5.8)
    fig.tight_layout()
    p = OUT / 'fig_conflicts.png'
    fig.savefig(p, dpi=200)
    plt.close(fig)
    return p.name


def table_fc2(m, rows):
    ppl = agg([r for r in rows if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
    dense = ppl['dense']['mean']
    h = ['<table><tr><th>Method (fc2 only, all layers)</th><th class=r>Array cells</th><th class=r>Stored weights</th>'
         '<th class=r>WikiText-2 val PPL</th><th class=r>vs dense</th></tr>']
    for c in FC2_ORDER:
        if c not in ppl:
            continue
        a = ppl[c]; r0 = a['rows'][0]
        rel = 100 * (a['mean'] / dense - 1)
        cls = ' class=hl' if c.startswith('dyn-coact') else ''
        ok = '' if c == 'dense' else (' ✓' if rel <= 10 else '')
        h.append(f'<tr{cls}><td>{LABEL[c]}</td><td class=r>{100 * r0["cells_frac"]:.1f}%</td>'
                 f'<td class=r>{100 * r0["stored_weights_frac"]:.1f}%</td><td class=r>{fmt(a)}</td>'
                 f'<td class=r>{"—" if c == "dense" else f"{rel:+.1f}%{ok}"}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_full(data):
    h = ['<table><tr><th>Model</th><th>Setting</th><th class=r>Array cells</th><th class=r>Stored weights</th>'
         '<th class=r>WT-2 val PPL</th><th class=r>vs dense</th></tr>']
    for m, rows in data.items():
        ppl = agg([r for r in rows if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
        if 'full62-dyn' not in ppl:
            continue
        dense = ppl['dense']['mean']
        for c in ['dyn-coact-a4', 'static-a4', 'full62-dyn', 'full62-static', 'full54-dyn', 'full54-static']:
            if c not in ppl:
                continue
            a = ppl[c]; r0 = a['rows'][0]; rel = 100 * (a['mean'] / dense - 1)
            cls = ' class=hl' if 'dyn' in c else ''
            lab = {'dyn-coact-a4': 'fc2 dynamic α=4 (rest dense)', 'static-a4': 'fc2 static α=4 (rest dense)'}.get(c, LABEL[c])
            h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{lab}</td><td class=r>{100 * r0["cells_frac"]:.1f}%</td>'
                     f'<td class=r>{100 * r0["stored_weights_frac"]:.1f}%</td><td class=r>{fmt(a)}</td>'
                     f'<td class=r>{rel:+.1f}%{" ✓" if rel <= 10 else ""}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_lmeval(data):
    metrics = [('piqa/acc', 'PIQA acc'), ('hellaswag/acc_norm', 'HellaSwag acc_norm'), ('arc_easy/acc_norm', 'ARC-e acc_norm')]
    h = ['<table><tr><th>Model</th><th>Method</th>' + ''.join(f'<th class=r>{n}</th>' for _, n in metrics) +
         '<th class=r>Mean</th></tr>']
    order = ['dense', 'dyn-coact-a2', 'dyn-coact-a4', 'dyn-coact-a8', 'dyn-contig-a4', 'static-a2', 'static-a4', 'nm24',
             'full62-dyn', 'full62-static']
    for m, rows in data.items():
        lm = {r['config']: r for r in rows if r.get('kind') == 'lmeval'}
        for c in order:
            if c not in lm:
                continue
            r = lm[c]; vals = [100 * r.get(k, float('nan')) for k, _ in metrics]
            cls = ' class=hl' if 'dyn-coact' in c or c == 'full62-dyn' else ''
            h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{LABEL[c]}</td>' + ''.join(f'<td class=r>{v:.1f}</td>' for v in vals) +
                     f'<td class=r>{sum(vals) / len(vals):.1f}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_conflicts(data):
    h = ['<table><tr><th>Model</th><th>Grouping</th><th class=r>α</th><th class=r>Groups active / token</th>'
         '<th class=r>Conflict rate (of active groups)</th><th class=r>Nonzero inputs dropped</th>'
         '<th class=r>Dropped |x|·‖w‖ energy</th></tr>']
    for m, rows in data.items():
        pr = [r for r in rows if r.get('kind') == 'ppl']
        for a in (2, 4, 8):
            for grp in ('coact', 'contig', 'random'):
                rs = [r for r in pr if r['config'] == f'dyn-{grp}-a{a}']
                if not rs:
                    continue
                g = lambda k: 100 * stt.mean(r[k] for r in rs)
                cls = ' class=hl' if grp == 'coact' else ''
                name = {'coact': 'co-firing (ours)', 'contig': 'fixed blocks (S2TA-style)', 'random': 'random'}[grp]
                h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{name}</td><td class=r>{a}</td>'
                         f'<td class=r>{g("group_activity"):.1f}%</td><td class=r>{g("conflict_rate_of_active_groups"):.1f}%</td>'
                         f'<td class=r>{g("dropped_fraction_of_active_inputs"):.2f}%</td>'
                         f'<td class=r>{g("dropped_energy_fraction"):.2f}%</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_hw(data):
    h = ['<table><tr><th>Model</th><th>Method</th><th class=r>Cells</th><th class=r>Cell-area (est.)</th>'
         '<th class=r>Stored weights</th><th class=r>Prefill speedup 128×128</th><th class=r>…if conflicts serialized</th>'
         '<th class=r>Prefill speedup 32×32</th></tr>']
    for m, rows in data.items():
        pr = {}
        for r in rows:
            if r.get('kind') == 'ppl':
                pr.setdefault(r['config'], r)
        for c in ['dyn-coact-a2', 'dyn-coact-a4', 'dyn-coact-a8', 'static-a2', 'static-a4', 'static-a8', 'nm24', 'full62-dyn', 'full62-static']:
            if c not in pr:
                continue
            t128 = [x for x in cm.table([pr[c]], m) if x['R'] == 128 and x['T'] == 2048][0]
            t32 = [x for x in cm.table([pr[c]], m) if x['R'] == 32 and x['T'] == 2048][0]
            cls = ' class=hl' if 'dyn' in c else ''
            ser = f'{t128["speedup_serialize"]:.2f}×' if 'dyn' in c else '—'
            h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{LABEL[c]}</td><td class=r>{100 * t128["cells"]:.1f}%</td>'
                     f'<td class=r>{100 * t128["area"]:.1f}%</td><td class=r>{100 * t128["stored_weights"]:.1f}%</td>'
                     f'<td class=r>{t128["speedup_drop"]:.2f}×</td><td class=r>{ser}</td><td class=r>{t32["speedup_drop"]:.2f}×</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def ctx(data):
    """Numbers used in the prose."""
    c = {}
    for m, rows in data.items():
        ppl = agg([r for r in rows if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
        c[m] = {k: v['mean'] for k, v in ppl.items()}
        c[m]['_n'] = {k: v['n'] for k, v in ppl.items()}
        cal = [r for r in rows if r.get('config') == 'calibration']
        if cal:
            c[m]['_fire'] = stt.mean(stt.mean(r['fire_rate_per_layer']) for r in cal)
    return c


def build(template):
    data = load()
    f1 = fig_ppl_vs_cells(data)
    f2 = fig_conflicts(data)
    parts = dict(FIG1=f1, FIG2=f2, TFULL=table_full(data), TLM=table_lmeval(data), TCONF=table_conflicts(data),
                 THW=table_hw(data))
    for m in data:
        parts[f'T_{m.replace("-", "_").replace(".", "p")}'] = table_fc2(m, data[m])
    caps = {'opt-1.3b': ('T13', 'Table 1b. OPT-1.3B, mean ± sd over 3 calibration seeds where shown (repair: fixed-mask OBS).'),
            'opt-6.7b': ('T67', 'Table 1c. OPT-6.7B, seed 0, 64 calibration windows (dynamic CC only; static baselines did not fit the time/GPU budget).')}
    for m, (key, cap) in caps.items():
        parts[key] = (table_fc2(m, data[m]) + f'<p class="cap"><b>{cap.split(".")[0]}.</b>{cap.split(".", 1)[1]}</p>') if m in data else ''
    html = Path(template).read_text()
    for k, v in parts.items():
        html = html.replace('{{' + k + '}}', v)
    (OUT / 'report.html').write_text(html)
    return ctx(data)


def pdf():
    chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    subprocess.run([chrome, '--headless', '--disable-gpu', '--no-pdf-header-footer',
                    f'--print-to-pdf={OUT / "report.pdf"}', (OUT / 'report.html').as_uri()],
                   check=True, capture_output=True)


# ---------------------------------------------------------------- compact tables (override the long ones)
SHORT = {
    'dense': 'Dense', 'dyn-coact-a2': 'Dynamic, co-firing groups α=2', 'dyn-coact-a4': 'Dynamic, co-firing groups α=4',
    'dyn-coact-a8': 'Dynamic, co-firing groups α=8', 'dyn-contig-a2': 'Dynamic, fixed blocks α=2', 'dyn-contig-a4': 'Dynamic, fixed blocks α=4',
    'dyn-contig-a8': 'Dynamic, fixed blocks α=8', 'dyn-random-a2': 'Dynamic, random groups α=2', 'dyn-random-a4': 'Dynamic, random groups α=4',
    'dyn-random-a8': 'Dynamic, random groups α=8', 'static-a2': 'Static CC + repair α=2 (team)', 'static-a4': 'Static CC + repair α=4',
    'static-a8': 'Static CC + repair α=8', 'nm24': '2:4 + repair', 'full62-dyn': 'fc2 dynamic α=4 + Q/K/O static pairs',
    'full62-static': 'fc2 static α=4 + Q/K/O static pairs',
}


def table_fc2_all(data):
    ms = [m for m in MODELS if m in data]
    ppl = {m: agg([r for r in data[m] if r.get('kind') == 'ppl'], 'wikitext2_val_ppl') for m in ms}
    h = ['<table><tr><th>fc2 method (all layers)</th><th class=r>Cells</th><th class=r>Stored wts</th>' +
         ''.join(f'<th class=r>{NICE[m]}</th>' for m in ms) + '</tr>']
    for c in FC2_ORDER:
        if not any(c in ppl[m] for m in ms):
            continue
        r0 = next(ppl[m][c]['rows'][0] for m in ms if c in ppl[m])
        cells = []
        for m in ms:
            if c not in ppl[m]:
                cells.append('<td class=r>—</td>'); continue
            a = ppl[m][c]; rel = 100 * (a['mean'] / ppl[m]['dense']['mean'] - 1)
            sd = f' ± {a["sd"]:.2f}' if a['n'] > 1 else ''
            mark = '' if c == 'dense' else f' <span class=small>({rel:+.1f}%{"✓" if rel <= 10 else ""})</span>'
            cells.append(f'<td class=r>{a["mean"]:.2f}{sd}{mark}</td>')
        cls = ' class=hl' if c.startswith('dyn-coact') else ''
        h.append(f'<tr{cls}><td>{SHORT[c]}</td><td class=r>{100 * r0["cells_frac"]:.1f}%</td>'
                 f'<td class=r>{100 * r0["stored_weights_frac"]:.0f}%</td>' + ''.join(cells) + '</tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_conflicts(data):  # noqa: F811  compact version
    h = ['<table><tr><th>Model</th><th>Grouping</th><th class=r>Inputs dropped α=2</th><th class=r>α=4</th><th class=r>α=8</th>'
         '<th class=r>Energy dropped α=4</th><th class=r>Groups active/token α=4</th></tr>']
    for m, rows in data.items():
        pr = [r for r in rows if r.get('kind') == 'ppl']
        for grp, name in [('coact', 'co-firing (ours)'), ('contig', 'fixed blocks'), ('random', 'random')]:
            vals = []
            for a in (2, 4, 8):
                rs = [r for r in pr if r['config'] == f'dyn-{grp}-a{a}']
                vals.append(f'{100 * stt.mean(r["dropped_fraction_of_active_inputs"] for r in rs):.1f}%' if rs else '—')
            rs4 = [r for r in pr if r['config'] == f'dyn-{grp}-a4']
            if not rs4:
                continue
            e4 = 100 * stt.mean(r['dropped_energy_fraction'] for r in rs4)
            g4 = 100 * stt.mean(r['group_activity'] for r in rs4)
            cls = ' class=hl' if grp == 'coact' else ''
            h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{name}</td>' + ''.join(f'<td class=r>{v}</td>' for v in vals) +
                     f'<td class=r>{e4:.2f}%</td><td class=r>{g4:.1f}%</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_hw(data):  # noqa: F811  compact version: one model (numbers are near-identical across models)
    m = 'opt-1.3b' if 'opt-1.3b' in data else next(iter(data))
    pr = {}
    for r in data[m]:
        if r.get('kind') == 'ppl':
            pr.setdefault(r['config'], r)
    h = ['<table><tr><th>Method</th><th class=r>Cells</th><th class=r>Cell area</th><th class=r>Stored weights</th>'
         '<th class=r>Prefill speedup 128×128</th><th class=r>conflicts serialized</th><th class=r>32×32</th></tr>']
    for c in ['dyn-coact-a2', 'dyn-coact-a4', 'dyn-coact-a8', 'static-a2', 'static-a4', 'nm24', 'full62-dyn']:
        if c not in pr:
            continue
        tab = cm.table([pr[c]], m)
        t128 = [x for x in tab if x['R'] == 128 and x['T'] == 2048][0]
        t32 = [x for x in tab if x['R'] == 32 and x['T'] == 2048][0]
        cls = ' class=hl' if 'dyn' in c else ''
        ser = f'{t128["speedup_serialize"]:.2f}×' if 'dyn' in c else '—'
        h.append(f'<tr{cls}><td>{SHORT[c]}</td><td class=r>{100 * t128["cells"]:.1f}%</td><td class=r>{100 * t128["area"]:.1f}%</td>'
                 f'<td class=r>{100 * t128["stored_weights"]:.1f}%</td><td class=r>{t128["speedup_drop"]:.2f}×</td>'
                 f'<td class=r>{ser}</td><td class=r>{t32["speedup_drop"]:.2f}×</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_lmeval(data):  # noqa: F811  compact
    metrics = [('piqa/acc', 'PIQA'), ('hellaswag/acc_norm', 'HellaSwag'), ('arc_easy/acc_norm', 'ARC-e')]
    h = ['<table><tr><th>Model</th><th>Method</th>' + ''.join(f'<th class=r>{n}</th>' for _, n in metrics) + '<th class=r>Mean</th></tr>']
    order = ['dense', 'dyn-coact-a2', 'dyn-coact-a4', 'dyn-coact-a8', 'dyn-contig-a4', 'static-a4', 'nm24', 'full62-dyn', 'full62-static']
    for m, rows in data.items():
        lm = {r['config']: r for r in rows if r.get('kind') == 'lmeval'}
        for c in order:
            if c not in lm:
                continue
            r = lm[c]; vals = [100 * r.get(k, float('nan')) for k, _ in metrics]
            cls = ' class=hl' if 'dyn' in c else ''
            h.append(f'<tr{cls}><td>{NICE[m]}</td><td>{SHORT[c]}</td>' + ''.join(f'<td class=r>{v:.1f}</td>' for v in vals) +
                     f'<td class=r>{sum(vals) / len(vals):.1f}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_full(data):  # noqa: F811  compact: models as columns
    ms = [m for m in MODELS if m in data and any(r['config'] == 'full62-dyn' for r in data[m])]
    ppl = {m: agg([r for r in data[m] if r.get('kind') == 'ppl'], 'wikitext2_val_ppl') for m in ms}
    lab = {'dyn-coact-a4': 'fc2 dynamic α=4, attention dense', 'static-a4': 'fc2 static α=4, attention dense',
           'full62-dyn': 'fc2 dynamic α=4 + Q/K/O static pairs', 'full62-static': 'fc2 static α=4 + Q/K/O static pairs',
           'full54-dyn': 'fc2 dynamic α=8 + Q/K/V/O static pairs', 'full54-static': 'fc2 static α=8 + Q/K/V/O static pairs'}
    h = ['<table><tr><th>Setting</th><th class=r>Cells</th><th class=r>Stored wts</th>' + ''.join(f'<th class=r>{NICE[m]}</th>' for m in ms) + '</tr>']
    for c in lab:
        r0 = ppl[ms[0]][c]['rows'][0]
        cells = []
        for m in ms:
            a = ppl[m][c]; rel = 100 * (a['mean'] / ppl[m]['dense']['mean'] - 1)
            cells.append(f'<td class=r>{a["mean"]:.2f} ± {a["sd"]:.2f} <span class=small>({rel:+.0f}%{"✓" if rel <= 10 else ""})</span></td>')
        cls = ' class=hl' if 'dyn' in c else ''
        h.append(f'<tr{cls}><td>{lab[c]}</td><td class=r>{100 * r0["cells_frac"]:.1f}%</td><td class=r>{100 * r0["stored_weights_frac"]:.0f}%</td>' + ''.join(cells) + '</tr>')
    h.append('</table>')
    return '\n'.join(h)


_build_orig = build


def build(template):  # noqa: F811
    c = _build_orig(template)
    html = (OUT / 'report.html').read_text()
    html = html.replace('{{TFC2}}', table_fc2_all(load()))
    (OUT / 'report.html').write_text(html)
    return c







# ---------------------------------------------------------------- team comparison + measured hardware
TEAM = [  # (model, label, cells %, val PPL, source) -- copied from the team repo reports
    ('opt-125m', 'Team: tile-sensitive static CC + LS (slides 3)', 87.5, 30.2255, 'validation/PHASE3_REPORT.md'),
    ('opt-125m', 'Team: tile-sensitive static CC + LS (slides 3)', 75.0, 35.7001, 'validation/PHASE3_REPORT.md'),
    ('opt-125m', 'Team: graph-sliced FFN + LS (slides 3)', 88.9, 31.9161, 'validation/PHASE3_REPORT.md'),
    ('opt-125m', 'Team: graph-sliced FFN + LS (slides 3)', 75.0, 41.2029, 'validation/PHASE3_REPORT.md'),
    ('opt-350m', 'Team: sensitivity-allocated static CC + LS', 87.5, 24.7232, 'validation/OPT350_PHASE4_REPORT.md'),
    ('opt-350m', 'Team: sensitivity-allocated static CC + LS', 75.0, 29.7286, 'validation/OPT350_PHASE4_REPORT.md'),
    ('opt-1.3b', 'Team: fc2 static CC + compaction (seed 0)', 90.0, 14.9302, 'validation/DIRECTIONS_SCREEN_REPORT.md'),
    ('opt-1.3b', 'Team: fc2 static CC + compaction (seed 0)', 87.5, 15.2994, 'validation/DIRECTIONS_SCREEN_REPORT.md'),
]
TEAM_DENSE = {'opt-125m': 28.8028, 'opt-350m': 22.7882, 'opt-1.3b': 15.1258}


def table_team(data):
    rows = []
    for m, lab, cells, ppl_, src in TEAM:
        rows.append((m, lab, cells, ppl_, None, False))
    for m in ('opt-125m', 'opt-1.3b'):
        if m not in data:
            continue
        p = agg([r for r in data[m] if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
        for c in ('dyn-coact-a2', 'dyn-coact-a4', 'dyn-coact-a8'):
            if c in p:
                rows.append((m, 'New: ' + SHORT[c].replace('Dynamic', 'dynamic CC'), 100 * p[c]['rows'][0]['cells_frac'], p[c]['mean'], p[c]['sd'], True))
    order = {'opt-125m': 0, 'opt-350m': 1, 'opt-1.3b': 2}
    rows.sort(key=lambda r: (order[r[0]], -r[2], r[5]))
    h = ['<table><tr><th>Model</th><th>Method</th><th class=r>Array cells</th><th class=r>WT-2 val PPL</th><th class=r>vs dense</th></tr>']
    for m, lab, cells, v, sd, new in rows:
        rel = 100 * (v / TEAM_DENSE[m] - 1)
        cls = ' class=hl' if new else ''
        sds = f' ± {sd:.2f}' if sd else ''
        name = {'opt-350m': 'OPT-350M'}.get(m, NICE.get(m, m))
        h.append(f'<tr{cls}><td>{name}</td><td>{lab}</td><td class=r>{cells:.1f}%</td><td class=r>{v:.2f}{sds}</td>'
                 f'<td class=r>{rel:+.1f}%{" ✓" if rel <= 10 else ""}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_hw_measured():
    p = ROOT_HW / 'summary.json'
    if not p.exists():
        return '<p><i>hardware results missing</i></p>'
    S = {r['name']: r for r in json.loads(p.read_text())}
    a1 = S['static_a1']
    post = 'post_repair_area_um2' in a1
    h = ['<table><tr><th>Cell (FP16×FP16+FP32 PE)</th><th class=r>α</th><th class=r>Flip-flops</th><th class=r>Mapped area µm²</th>'
         '<th class=r>vs plain PE</th>' + ('<th class=r>Post-route area vs plain</th><th class=r>Reg-to-reg period needed</th>' if post else '') +
         '<th class=r>Checks</th></tr>']
    for name, lab in [('static_a1', 'Plain PE (no combining)'), ('static_a2', 'Static CC cell (team RTL)'), ('dynamic_a2', 'Dynamic CC cell (new)'),
                      ('static_a4', 'Static CC cell (team RTL)'), ('dynamic_a4', 'Dynamic CC cell (new)'),
                      ('static_a8', 'Static CC cell (team RTL)'), ('dynamic_a8', 'Dynamic CC cell (new)')]:
        r = S[name]; a = r['params']['ALPHA']
        cls = ' class=hl' if name.startswith('dynamic') else ''
        extra = ''
        if post:
            pr = r.get('post_repair_area_vs_static_a1'); rp = r.get('register_period_requirement_ns')
            extra = f'<td class=r>{"—" if pr is None else f"{100 * (pr - 1):+.1f}%"}</td><td class=r>{"—" if rp is None else f"{rp:.2f} ns"}</td>'
        h.append(f'<tr{cls}><td>{lab}</td><td class=r>{a}</td><td class=r>{r["flops"]}</td><td class=r>{r["mapped_area_um2"]:.1f}</td>'
                 f'<td class=r>{100 * (r["mapped_area_vs_static_a1"] - 1):+.1f}%</td>{extra}<td class=r>RTL ✓ gate ✓ ({r["vectors"]:,})</td></tr>')
    h.append('</table>')
    h.append('<table><tr><th>Edge selector (one per array line)</th><th class=r>α</th><th class=r>Mapped area µm²</th>'
             '<th class=r>Per cell, 128 columns</th><th class=r>Per cell, 32 columns</th>' + ('<th class=r>Reg-to-reg period needed</th>' if post else '') +
             '<th class=r>Checks</th></tr>')
    for a in (2, 4, 8):
        for rule, lab in [(0, 'Exact rule: largest |x|·‖w‖'), (1, 'Cheap rule: largest |x|')]:
            r = S[f'edge_r{rule}_a{a}']
            cls = ' class=hl' if rule == 1 else ''
            pc128 = 100 * r['mapped_area_um2'] / 128 / a1['mapped_area_um2']
            pc32 = 100 * r['mapped_area_um2'] / 32 / a1['mapped_area_um2']
            extra = ''
            if post:
                rp = r.get('register_period_requirement_ns')
                extra = f'<td class=r>{"—" if rp is None else f"{rp:.2f} ns"}</td>'
            h.append(f'<tr{cls}><td>{lab}</td><td class=r>{a}</td><td class=r>{r["mapped_area_um2"]:.1f}</td>'
                     f'<td class=r>+{pc128:.2f}%</td><td class=r>+{pc32:.2f}%</td>{extra}<td class=r>RTL ✓ gate ✓ ({r["vectors"]:,})</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


def table_rules(rows_by_rule):
    """rows_by_rule: {rule: [result rows]} from results/opt-125m-rule-*.jsonl"""
    h = ['<table><tr><th>Conflict rule (OPT-125M, co-firing groups)</th><th class=r>α=2</th><th class=r>α=4</th><th class=r>α=8</th><th class=r>Edge area α=4</th></tr>']
    names = {'score': 'Exact: keep largest |x|·‖w‖ (used in all results above)', 'mag': 'Cheap: keep largest |x|',
             'first': 'Cheapest: fixed priority (first active)'}
    S = {}
    p = ROOT_HW / 'summary.json'
    if p.exists():
        S = {r['name']: r for r in json.loads(p.read_text())}
    dense = None
    for rule in ('score', 'mag', 'first'):
        rs = rows_by_rule.get(rule)
        if not rs:
            continue
        a = agg([r for r in rs if r.get('kind') == 'ppl'], 'wikitext2_val_ppl')
        dense = dense or a.get('dense', {}).get('mean')
        cells = []
        for al in (2, 4, 8):
            c = f'dyn-coact-a{al}'
            if c in a:
                rel = 100 * (a[c]['mean'] / dense - 1) if dense else 0
                cells.append(f'<td class=r>{a[c]["mean"]:.2f} ± {a[c]["sd"]:.2f} <span class=small>({rel:+.1f}%)</span></td>')
            else:
                cells.append('<td class=r>—</td>')
        ea = {'score': S.get('edge_r0_a4', {}).get('mapped_area_um2'), 'mag': S.get('edge_r1_a4', {}).get('mapped_area_um2')}.get(rule)
        cls = ' class=hl' if rule == 'mag' else ''
        h.append(f'<tr{cls}><td>{names[rule]}</td>' + ''.join(cells) + f'<td class=r>{"tiny (priority encoder; not synthesized)" if rule == "first" else (f"{ea:.0f} µm²" if ea else "—")}</td></tr>')
    h.append('</table>')
    return '\n'.join(h)


ROOT_HW = Path(__file__).resolve().parents[1] / 'validation/results/dyn_hw'
_build_orig2 = build


def build(template):  # noqa: F811
    c = _build_orig2(template)
    html = (OUT / 'report.html').read_text()
    rules = {}
    for rule in ('score', 'mag', 'first'):
        f = RES / f'opt-125m-rule-{rule}.jsonl'
        if f.exists():
            rules[rule] = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    html = html.replace('{{TTEAM}}', table_team(load())).replace('{{THWM}}', table_hw_measured()).replace('{{TRULES}}', table_rules(rules))
    (OUT / 'report.html').write_text(html)
    return c


if __name__ == '__main__':
    c = build(sys.argv[1] if len(sys.argv) > 1 else HERE / 'report_template.html')
    print(json.dumps(c, indent=1, default=str)[:4000])
    if '--pdf' in sys.argv:
        pdf()
