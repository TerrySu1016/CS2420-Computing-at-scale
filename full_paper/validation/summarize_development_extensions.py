"""Strict CPU-only reports for the frozen scale and component extensions.

Reports are emitted only for complete declared matrices. No configuration is
changed or selected for a new evaluation here; frontiers use measured points.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.summarize_phase4_extensions import (
    digest, interval_text, load_ledger, nll, ratio_interval,
)

RESULTS = ROOT / 'validation/results'
SCOPE = ('10,000 paired C4 document resamples, conditional on the specified fixed '
         'calibration pipelines. These are development comparisons, without '
         'coverage over future calibration seeds or correction for multiple tests.')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf8'))


def ledger(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf8').splitlines()]


def emit(stem, summary, lines):
    summary.update(complete=True, interval_scope=SCOPE, summary_source_sha256=digest(__file__))
    (RESULTS / f'{stem}_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    (ROOT / 'validation' / f'{stem.upper()}_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Verified complete matrix:', stem, summary['completed_points'])


def verify_metrics(row, dense):
    for field in ['heldout_sha256', 'validation_sha256']:
        assert row[field] == dense[field]
    nll(row, 'validation', 122)
    nll(row, 'c4_heldout', 64)


def opt350():
    methods = ['graph_sensitive', 'cc_sensitive']
    ratios = [.9, .875, .85]
    expected = [(m, r, s) for m in methods for r in ratios for s in range(3)]
    key = lambda row: (row['config']['recipe'], row['config']['rho'], row['config']['seed'])
    rows, summary = load_ledger('opt350_refined.jsonl', expected, key)
    by = {key(row): row for row in rows}
    initial_path = RESULTS / 'opt350_phase4.jsonl'
    initial = ledger(initial_path)
    dense = next(r for r in initial if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
    launch_path = ROOT / 'validation/opt350_refinement_launch.json'
    launch = read(launch_path)
    assert launch['seeds'] == [0, 1, 2] and launch['ratios'] == ratios
    reused = []
    for row in rows:
        method, rho, seed = key(row)
        verify_metrics(row, dense)
        assert row['model_revision'] == dense['model_revision']
        hw = row['hardware']
        assert hw['tiles'] == 16 * math.floor(18432 * rho / 16 + 1e-9)
        assert hw['head_tiles'] + hw['input_output_projection_tiles'] == 1636
        assert len(row['allocation']) == (24 if method == 'graph_sensitive' else 144)
        if method == 'graph_sensitive':
            widths = list(row['allocation'].values())
            assert all(2048 <= w <= 4096 and w % 128 == 0 for w in widths)
            actual = 6144 + 16 * sum(w // 128 for w in widths)
        else:
            actual = sum(math.ceil(m / 128) * math.ceil(
                row['allocation'][k.split('.layers.', 1)[1].removesuffix('.weight')] / 128)
                for k, (m, _) in hw['block_shapes'].items())
            assert all(x['solver']['kept_kkt_relative_residual'] < 1e-4 for x in row['layers'])
        assert actual == hw['tiles']
        if row.get('record_type') == 'explicit_historical_reuse':
            assert rho == .875 and seed == 0
            assert row['source_ledger_sha256'] == digest(initial_path)
            assert row['extension_launch_sha256'] == digest(launch_path)
            old = next(x for x in initial if x['status'] == 'completed' and key(x) == key(row))
            assert all(row[k] == old[k] for k in old)
            reused.append(key(row))
        assert row['calibration_sha256'] == by[(methods[1 - methods.index(method)], rho, seed)]['calibration_sha256']
    assert len(reused) == 2
    assert len({by[(methods[0], ratios[0], s)]['calibration_sha256'] for s in range(3)}) == 3
    for seed in range(3):
        assert len({r['calibration_sha256'] for r in rows if r['config']['seed'] == seed}) == 1

    series, pairs, frontiers = [], [], []
    lines = ['# OPT-350M adaptive robustness and quality frontier', '',
             'This extension was declared after viewing the initial seed-0 87.5% result. '
             'It is development evidence, not independent confirmation. Eighteen points comprise '
             'sixteen new runs and two exact initial references; the earlier 75% failures remain '
             'in the [initial report](./OPT350_PHASE4_REPORT.md).', '',
             f"Dense WT PPL: {dense['validation']['ppl']:.4f}; C4 PPL: {dense['c4_heldout']['ppl']:.4f}.", '',
             '| Method | Nominal budget | Block tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |',
             '|---|---:|---:|---|---|']
    for method in methods:
        for rho in ratios:
            rr = [by[(method, rho, s)] for s in range(3)]
            point = {'method': method, 'rho': rho, 'tiles': rr[0]['hardware']['tiles']}
            for split in ['validation', 'c4_heldout']:
                values = [r[split]['ppl'] for r in rr]
                point[split] = {'ppl_by_seed': values, 'mean_ppl': float(np.mean(values)),
                                'max_relative_ppl': max(values) / dense[split]['ppl']}
            point['c4_to_dense'] = ratio_interval(
                np.mean([nll(r, 'c4_heldout', 64) for r in rr], axis=0), nll(dense, 'c4_heldout', 64))
            series.append(point)
            lines.append(f'| {method} | {rho:.1%} | {point["tiles"]} | ' +
                         ' / '.join(f'{v:.4f}' for v in point['validation']['ppl_by_seed']) + ' | ' +
                         ' / '.join(f'{v:.4f}' for v in point['c4_heldout']['ppl_by_seed']) + ' |')
    lines += ['', '## Matched-work paired comparisons', '', SCOPE, '',
              'C4 ratios below one favor CC. Intervals below average document-level NLL differences '
              'over the three fixed calibration pipelines before resampling documents.', '',
              '| Nominal budget | CC / channel C4 PPL [95% CI] | Per-seed mean NLL difference |',
              '|---:|---:|---|']
    for rho in ratios:
        a = np.array([nll(by[('cc_sensitive', rho, s)], 'c4_heldout', 64) for s in range(3)])
        b = np.array([nll(by[('graph_sensitive', rho, s)], 'c4_heldout', 64) for s in range(3)])
        interval = ratio_interval(a.mean(0), b.mean(0))
        pairs.append({'rho': rho, **interval, 'per_seed_nll_difference': (a - b).mean(1).tolist()})
        lines.append(f'| {rho:.1%} | {interval_text(interval)} | ' +
                     ' / '.join(f'{v:.6f}' for v in (a - b).mean(1)) + ' |')
    lines += ['', '## Same-quality work allowance', '',
              'Every seed must pass both development datasets. Choose only measured settings, with '
              'dense fallback. No interpolation or continuous-optimum claim. One tile denotes a '
              '128-square linear work unit; it is not measured latency.', '',
              'The three-seed grid starts at 90% retention. A dense fallback means no '
              'tested compressed point passes; milder unmeasured budgets above 90% '
              'may still satisfy the quality limit.', '',
              '| PPL limit | Channel tiles | CC tiles | Extra CC-work allowance at equal clock | '
              'Ideal linear-only gain, including head/projections |',
              '|---:|---:|---:|---:|---:|']
    for tolerance in [.05, .1]:
        selected = {}
        for method in methods:
            valid = [p for p in series if p['method'] == method and
                     all(p[s]['max_relative_ppl'] <= 1 + tolerance for s in ['validation', 'c4_heldout'])]
            chosen = min(valid, key=lambda p: p['tiles']) if valid else {'tiles': 18432, 'rho': 1.}
            selected[method] = {k: chosen[k] for k in ['tiles', 'rho']}
        ref, cc = selected['graph_sensitive']['tiles'], selected['cc_sensitive']['tiles']
        gain = (ref + 1636) / (cc + 1636) - 1
        frontiers.append({'ppl_tolerance': tolerance, 'criterion': 'both', 'selected': selected,
                          'equal_clock_extra_work_allowance': ref - cc,
                          'ideal_linear_gain_including_unchanged': gain})
        lines.append(f'| +{tolerance:.0%} | {ref} | {cc} | {ref - cc} | {gain:.3%} |')
    lines += ['', 'The unchanged vocabulary head and embedding projections cost 1,636 additional tiles. '
              'Attention products, nonlinearities, memory traffic, selection stalls, clock loss and '
              'provisioned selector area are excluded from these work counts. Read the '
              '[hardware evidence](./FP_MAC_REPORT.md) before interpreting payoff.', '',
              '![Development curves](./figures/phase4/opt350_refined.png)', '',
              '[Declared protocol](./OPT350_REFINEMENT_PROTOCOL.md) | '
              '[Raw attempts](./results/opt350_refined.jsonl)']
    summary.update(series=series, paired_comparisons=pairs, matched_quality_frontiers=frontiers,
                   explicit_reuse_points=len(reused), launch_sha256=digest(launch_path),
                   original_ledger_sha256=digest(initial_path), model_revision=dense['model_revision'],
                   unchanged_linear_tiles=1636, development_only=True)
    plot_scale(series, dense)
    emit('opt350_refined', summary, lines)


def plot_scale(series, dense):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['pdf.fonttype'] = 42
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), layout='constrained')
    for method, label, color in [('graph_sensitive', 'Adaptive channel + LS', '#484848'),
                                  ('cc_sensitive', 'Adaptive CC + LS', '#237B75')]:
        points = sorted([p for p in series if p['method'] == method], key=lambda p: p['tiles'])
        x = [p['tiles'] + 1636 for p in points]
        axes[0].plot(x, [p['validation']['mean_ppl'] / dense['validation']['ppl'] for p in points],
                     '-o', color=color, label=label)
        ratios = np.array([p['c4_to_dense']['ppl_ratio'] for p in points])
        cis = np.array([p['c4_to_dense']['paired_document_95_ci'] for p in points])
        axes[1].errorbar(x, ratios, yerr=[ratios - cis[:, 0], cis[:, 1] - ratios],
                         fmt='-o', capsize=3, color=color, label=label)
    for ax, title in zip(axes, ['WT: three development pipelines', 'C4: conditional document intervals']):
        ax.set(title=title, xlabel='Linear tiles including head / projections', ylabel='PPL / dense PPL')
        ax.axhline(1.05, color='grey', ls=':')
        ax.axhline(1.1, color='grey', ls='--')
        ax.grid(alpha=.15)
        ax.legend(fontsize=8)
    out = ROOT / 'validation/figures/phase4'
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / 'opt350_refined.png', dpi=180)
    fig.savefig(out / 'opt350_refined.pdf')
    plt.close(fig)


def components():
    configs = [(m, 128) for m in ['ria', 'graph', 'fixed', 'swap', 'ria_no_ls']]
    configs += [(m, n) for n in [32, 64] for m in ['ria', 'graph']]
    key = lambda row: (row['config']['method'], row['config']['ncal'])
    rows, summary = load_ledger('component_ablations.jsonl', configs, key)
    by = {key(row): row for row in rows}
    launch_path = ROOT / 'validation/component_ablation_launch.json'
    assert read(launch_path)['configs'] == [list(c) for c in configs]
    coarse_path, prior_path = RESULTS / 'phase4_curves.jsonl', RESULTS / 'phase3.jsonl'
    coarse, prior = ledger(coarse_path), ledger(prior_path)
    dense = next(r for r in prior if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
    original_cc = next(r for r in prior if r['status'] == 'completed' and
                       r['config']['recipe'] == 'tile_sensitive_cc' and
                       r['config']['seed'] == 0 and r['config']['rho'] == .875)
    original_masks = {p['key']: p['mask_sha256'] for p in original_cc['layers'] if p['compressed']}
    for row in rows:
        method, count = key(row)
        assert row['config']['seed'] == 0 and row['config']['rho'] == .875
        assert row['launch_sha256'] == digest(launch_path)
        verify_metrics(row, dense)
        assert row['hardware']['tiles'] == 4536 and row['hardware']['head_tiles'] == 2358
        if row.get('record_type') == 'explicit_historical_reuse':
            assert (method, count) in [('ria', 128), ('graph', 128)]
            assert row['source_ledger_sha256'] == digest(coarse_path)
            old = next(r for r in coarse if r['status'] == 'completed' and r['config'] == row['source_config'])
            for field in ['validation', 'c4_heldout', 'hardware', 'calibration_sha256']:
                assert row[field] == old[field]
            continue
        if method == 'graph':
            widths = row['allocation']
            assert len(widths) == 12 and all(1536 <= w <= 3072 and w % 128 == 0 for w in widths)
            assert 1728 + 12 * sum(w // 128 for w in widths) == 4536
        else:
            assert row['reference_execution_checked']
            actual = 0
            for name, count_columns in row['allocation'].items():
                family = name.split('.', 1)[1]
                output_dim = 3072 if family == 'fc1' else 768
                actual += math.ceil(output_dim / 128) * math.ceil(count_columns / 128)
            assert actual == 4536
            for layer in row['layers']:
                groups = layer['groups']
                assert len(groups) == row['allocation'][layer['key']]
                assert all(1 <= len(g) <= 2 for g in groups)
                flat = [x for group in groups for x in group]
                assert sorted(flat) == list(range(len(flat)))
                if method == 'fixed':
                    assert all(len(g) == 1 or (g[0] % 2 == 0 and g[1] == g[0] + 1) for g in groups)
            if count == 128:
                assert row['allocation'] == original_cc['allocation']
            if method == 'ria_no_ls':
                assert {p['key']: p['mask_sha256'] for p in row['layers']} == original_masks
        assert row['calibration_sha256'] == by[('ria', count)]['calibration_sha256']
    hashes = {n: by[('ria', n)]['calibration_sha256'] for n in [32, 64, 128]}
    assert len(set(hashes.values())) == 3
    for count in [32, 64]:
        cache = ROOT / f'.cache/proposalc/phase4_components/n{count}/cache_seed0.json'
        meta = read(cache)
        assert meta['status'] == 'completed' and meta['calibration_sequences'] == count
        assert meta['calibration_sha256'] == hashes[count]
        assert by[('ria', count)]['moment_sha256'] == by[('graph', count)]['moment_sha256'] == meta['moment_sha256']

    points, pairs = [], []
    lines = ['# Full-pipeline component checks', '',
             'Nine declared configurations at OPT-125M seed 0 and 4,536 block tiles: '
             'seven new evaluations plus two exact 128-sequence references. '
             'All use development WT/C4 data and the same unchanged 2,358-tile vocabulary head.', '',
             '| Method | Calibration sequences | WT PPL | C4 PPL |', '|---|---:|---:|---:|']
    for method, count in configs:
        row = by[(method, count)]
        point = {'method': method, 'ncal': count, 'tiles': 4536,
                 'wt_ppl': row['validation']['ppl'], 'c4_ppl': row['c4_heldout']['ppl']}
        points.append(point)
        lines.append(f'| {method} | {count} | {point["wt_ppl"]:.4f} | {point["c4_ppl"]:.4f} |')
    comparisons = [((m, 128), ('ria', 128)) for m in ['fixed', 'swap', 'ria_no_ls']]
    comparisons += [((m, n), (m, 128)) for m in ['ria', 'graph'] for n in [32, 64]]
    comparisons += [(('ria', n), ('graph', n)) for n in [32, 64, 128]]
    lines += ['', '## Paired C4 comparisons', '', SCOPE, '',
              'Ratios below one favor the first configuration. Calibration amount changes the entire '
              'pipeline: moments, grouping, own-method sensitivity and allocation, as well as LS. '
              'Grouping uses the frozen 128-sequence allocation. The no-LS control has exactly the '
              'same support hashes as its compensated reference.', '',
              '| First / second | PPL ratio [95% CI] |', '|---|---:|']
    for first, second in comparisons:
        interval = ratio_interval(nll(by[first], 'c4_heldout', 64), nll(by[second], 'c4_heldout', 64))
        pairs.append({'first': first, 'second': second, **interval})
        lines.append(f'| {first[0]} n={first[1]} / {second[0]} n={second[1]} | {interval_text(interval)} |')
    lines += ['', 'The bounded random-swap control uses the existing implementation with 4N proposals; '
              'this is not an equal-runtime search comparison. A single calibration seed cannot '
              'establish a general ordering of grouping algorithms. Alpha remains 2 in every case.', '',
              '[Declared protocol](./COMPONENT_ABLATION_PROTOCOL.md) | '
              '[Raw attempts](./results/component_ablations.jsonl)']
    summary.update(points=points, paired_comparisons=pairs, explicit_reuse_points=2,
                   launch_sha256=digest(launch_path), calibration_hashes=hashes,
                   same_support_without_ls_verified=True, development_only=True)
    emit('component_ablations', summary, lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['opt350', 'components'])
    args = parser.parse_args()
    {'opt350': opt350, 'components': components}[args.stage]()
