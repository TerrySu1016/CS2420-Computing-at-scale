"""Validate completed extension ledgers and report conditional paired intervals.

No GPU work and no new configuration selection. Run one named stage after its
declared ledger is complete. Incomplete ledgers fail instead of producing a
report that looks final.
"""
import argparse
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'validation/results'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_ledger(name, expected, key):
    path = RESULTS / name
    attempts = [json.loads(line) for line in path.read_text().splitlines()]
    rows = [r for r in attempts if r['status'] == 'completed']
    assert len(rows) == len(expected)
    assert len({key(r) for r in rows}) == len(rows)
    assert {key(r) for r in rows} == set(expected)
    for row in rows:
        sources = row.get('source_sha256', {})
        if isinstance(sources, dict):
            for name, sha in sources.items():
                archived = ROOT / 'validation/source_snapshots' / (sha + Path(name).suffix)
                assert archived.exists() and digest(archived) == sha
    return rows, {
        'ledger_sha256': digest(path),
        'completed_points': len(rows),
        'retained_failed_attempts': sum(r['status'] == 'failed' for r in attempts),
    }


def nll(row, split, count):
    values = np.asarray(row[split]['window_nll'], dtype=float)
    assert values.shape == (count,) and np.isfinite(values).all()
    assert row[split]['windows'] == count and row[split]['scored_tokens'] == count * 2047
    if split.startswith('c4'):
        assert row[split]['dropped_tail_tokens'] == 0
    assert math.isclose(float(np.exp(values.mean())), row[split]['ppl'], rel_tol=1e-12)
    return values


def ratio_interval(first, second, seed=2420411):
    """Paired document bootstrap, conditional on the supplied fixed pipelines."""
    delta = np.asarray(first) - np.asarray(second)
    assert delta.ndim == 1 and np.isfinite(delta).all()
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(delta), size=(10000, len(delta)))
    return {
        'ppl_ratio': float(np.exp(delta.mean())),
        'paired_document_95_ci': np.exp(np.quantile(delta[draws].mean(1), [.025, .975])).tolist(),
        'mean_nll_difference': float(delta.mean()),
    }


def interval_text(result):
    lo, hi = result['paired_document_95_ci']
    return f"{result['ppl_ratio']:.4f} [{lo:.4f}, {hi:.4f}]"


def write(name, summary, lines):
    summary['complete'] = True
    summary['summary_source_sha256'] = digest(Path(__file__))
    (RESULTS / (name + '_summary.json')).write_text(json.dumps(summary, indent=2))
    (ROOT / 'validation' / (name.upper() + '_REPORT.md')).write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Verified and summarized', name, summary['completed_points'])


def second_model():
    expected = [('dense', 1.)] + [(m, r) for r in [.875, .75]
                                for m in ['cc_fixed', 'cc_sensitive', 'graph_sensitive']]
    rows, summary = load_ledger('opt350_phase4.jsonl', expected,
                               lambda r: (r['config']['recipe'], r['config']['rho']))
    by = {(r['config']['recipe'], r['config']['rho']): r for r in rows}
    dense = by[('dense', 1.)]
    for row in rows:
        assert row['config']['seed'] == 0
        assert row['model_revision'] == dense['model_revision']
        assert row['heldout_sha256'] == dense['heldout_sha256']
        assert row['validation_sha256'] == dense['validation_sha256']
        assert row['calibration_sha256'] == dense['calibration_sha256']
        nll(row, 'validation', 122)
        nll(row, 'c4_heldout', 64)
        hw = row['hardware']
        assert hw['head_tiles'] == 1572 and hw['input_output_projection_tiles'] == 64
        assert hw['tiles'] == 16 * math.floor(18432 * row['config']['rho'] / 16 + 1e-9)
    points = []
    pairs = []
    lines = ['# OPT-350M development check', '',
             'One calibration seed, two prespecified budgets, 122 full 2,048-token WT validation windows '
             '(1,193 trailing tokens omitted) and 64 C4 development documents. '
             'Intervals resample paired C4 documents 10,000 times, conditional on a fixed model; '
             'they do not establish robustness over seeds or model families.', '',
             'OPT-350M differs from OPT-125M in depth, width, post-layer normalization and embedding projections. '
             'This is a second checkpoint check, not a controlled model-size experiment.', '',
             'Here cc_fixed means fixed integer allocation across layers; its groups still use RIA reallocation. '
             'It is distinct from the later fixed-consecutive-group ablation.', '',
             '| Method | Block tiles | WT PPL | C4 PPL | C4 / dense [95% CI] | Both datasets within +10%? |',
             '|---|---:|---:|---:|---:|---|']
    for method, rho in expected:
        row = by[(method, rho)]
        interval = ratio_interval(nll(row, 'c4_heldout', 64), nll(dense, 'c4_heldout', 64))
        gates = {str(t): all(row[s]['ppl'] <= (1 + t) * dense[s]['ppl']
                            for s in ['validation', 'c4_heldout']) for t in [.05, .1]}
        point = {'method': method, 'rho': rho, 'tiles': row['hardware']['tiles'],
                 'wt_ppl': row['validation']['ppl'], 'c4_ppl': row['c4_heldout']['ppl'],
                 'c4_to_dense': interval, 'both_dataset_point_gates': gates,
                 'peak_allocated_MiB': row['peak_allocated_MiB']}
        points.append(point)
        lines.append(f"| {method} ({rho:.1%}) | {point['tiles']} | {point['wt_ppl']:.4f} | "
                     f"{point['c4_ppl']:.4f} | {interval_text(interval)} | {gates['0.1']} |")
    lines += ['', '## Matched-work comparison', '',
              'Ratios below are CC / channel-pruned PPL; below one favors CC. Both methods pay the same '
              'block tile work at each budget, before charging CC routing. This is not a same-quality cost frontier.', '',
              '| Budget | CC / channel C4 PPL [95% CI] |', '|---|---:|']
    for rho in [.875, .75]:
        interval = ratio_interval(nll(by[('cc_sensitive', rho)], 'c4_heldout', 64),
                                  nll(by[('graph_sensitive', rho)], 'c4_heldout', 64))
        pairs.append({'rho': rho, **interval})
        lines.append(f'| {rho:.1%} | {interval_text(interval)} |')
    lines += ['', 'The dense model uses 18,432 block tiles plus 1,636 unchanged head/projection tiles. '
              'Tile counts omit attention matrix products, nonlinearities, routing and the memory schedule; '
              'they are work proxies, not measured end-to-end speedups.', '',
              '[Protocol](./PHASE4_SECOND_MODEL_PROTOCOL.md) · [Raw attempts](./results/opt350_phase4.jsonl)']
    summary.update(points=points, paired_comparisons=pairs, model_revision=dense['model_revision'],
                   interval_scope='Paired development documents, conditional on calibration seed 0.')
    write('opt350_phase4', summary, lines)


def alpha():
    expected = [(a, r) for r in [.875, .75] for a in [2, 4, 8]]
    rows, summary = load_ledger('alpha_ablation.jsonl', expected,
                               lambda r: (r['config']['alpha'], r['config']['rho']))
    by = {(r['config']['alpha'], r['config']['rho']): r for r in rows}
    points = []
    lines = ['# Maximum group-size ablation', '',
             'Four new alpha-4/8 evaluations and two explicitly reused alpha-2 evaluations. '
             'All use the same seed-0 operator budgets and primal LS. Larger groups do not receive '
             'a newly optimized allocation or a larger eligible operator set.', '',
             '| Budget | Alpha | Block tiles | WT PPL | C4 PPL | C4 / alpha-2 [95% CI] | Minimum selector bits |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for a, rho in expected:
        row, ref = by[(a, rho)], by[(2, rho)]
        assert row['config']['seed'] == 0
        for field in ['calibration_sha256', 'heldout_sha256', 'validation_sha256']:
            assert row[field] == ref[field]
        assert row['hardware']['tiles'] == ref['hardware']['tiles']
        nll(row, 'validation', 122)
        interval = ratio_interval(nll(row, 'c4_heldout', 64), nll(ref, 'c4_heldout', 64))
        if a == 2:
            assert row['record_type'] == 'explicit_historical_reuse'
            assert row['source_ledger_sha256'] == digest(RESULTS / 'phase3.jsonl')
        else:
            assert row['reference_execution_checked']
            for layer in row['layers']:
                groups = layer['groups']
                assert all(1 <= len(g) <= a for g in groups)
                assert len(groups) == row['allocation'][layer['key']]
                flat = [x for g in groups for x in g]
                assert sorted(flat) == list(range(len(flat)))
        point = {'alpha': a, 'rho': rho, 'tiles': row['hardware']['tiles'],
                 'wt_ppl': row['validation']['ppl'], 'c4_ppl': row['c4_heldout']['ppl'],
                 'c4_to_alpha2': interval, 'selector_bits': row['hardware']['selector_bits'],
                 'encoding_ratio': row['hardware']['encoding_ratio_excluding_alignment']}
        uniform_bits=sum(h['packed_shape'][0]*h['packed_shape'][1]*int(math.log2(a))
                         for h in row['hardware']['layers'] if h['packed_shape'][1]<h['original_shape'][1])
        if a>2:
            assert uniform_bits==row['hardware']['selector_bits_uniform_compressed_ops']
        point['uniform_width_selector_bits_compressed_operators']=uniform_bits
        points.append(point)
        lines.append(f"| {rho:.1%} | {a} | {point['tiles']} | {point['wt_ppl']:.4f} | {point['c4_ppl']:.4f} | "
                     f"{interval_text(interval)} | {point['selector_bits']:,} |")
    lines += ['', 'Intervals use 10,000 paired development-document resamples, conditional on one calibration seed. '
              'Selector bits are a compact encoding minimum, not actual SRAM allocation. '
              'The group builder is a greedy extension of fixed RIA partitions, not an optimal search.', '',
              '## Selector encoding is not selector logic area', '',
              '| Budget | Alpha | Compact selector bits | Fixed-width selector bits in compressed operators | '
              'Compact total block encoding / dense FP16 values |', '|---:|---:|---:|---:|---:|']
    for point in points:
        lines.append(f"| {point['rho']:.1%} | {point['alpha']} | {point['selector_bits']:,} | "
                     f"{point['uniform_width_selector_bits_compressed_operators']:,} | {point['encoding_ratio']:.5f} |")
    lines += ['', 'The compact minimum can fall as alpha rises at fixed group count: more removals are '
              'concentrated in fewer multi-input groups, while singleton groups need no selector bits. '
              'A fixed-width implementation reserves log2(alpha) bits per packed cell instead. '
              'Neither estimate measures allocated SRAM, alignment, traffic or logic area.', '',
              'Consult [the integrated floating-point broadcast report](./FP_BROADCAST_REPORT.md) for '
              'arithmetic and shared-input logic measured together, and [the frontend report](./HARDWARE_FRONTEND_REPORT.md) '
              'for the isolated input network. Larger alpha costs more cell area in both studies; '
              'neither is a full-chip measurement.', '',
              '[Protocol](./ALPHA_ABLATION_PROTOCOL.md) · [Raw attempts](./results/alpha_ablation.jsonl)']
    summary.update(points=points, interval_scope='Paired development documents, conditional on seed 0.')
    write('alpha_ablation', summary, lines)


def confirmation():
    choices_path = ROOT / 'validation/phase4_confirmation_choices.json'
    choices = json.loads(choices_path.read_text())
    expected = [('dense', 3)] + [(m, s) for s in [3, 4] for m in ['cc_sensitive', 'graph_sensitive']]
    rows, summary = load_ledger('phase4_confirmation.jsonl', expected,
                               lambda r: (r['config']['recipe'], r['config']['seed']))
    by = {(r['config']['recipe'], r['config']['seed']): r for r in rows}
    hold_path = ROOT / 'validation/phase4_confirmation.json'
    assert digest(hold_path) == choices['confirmation_manifest_sha256']
    hold = json.loads(hold_path.read_text())
    dense = by[('dense', 3)]
    dnll = nll(dense, 'c4_confirmation', 128)
    points, pairs, method_gates = [], [], {}
    lines = ['# Fresh-data primary confirmation', '',
             'The two alpha-2 methods and their separate budgets were frozen before any outcome on these '
             '128 new C4 documents. Calibration seeds 3 and 4 are new; seeds 0–2 and the WT validation set '
             'remain development evidence. These C4 documents are sampled from the pinned training shard '
             'with calibration/development document and text-hash exclusions; no pretraining-contamination '
             'claim is made.', '',
             f"New dense C4 PPL: **{dense['c4_confirmation']['ppl']:.4f}**. Prespecified gate: each fresh "
             'seed must individually remain within +10%. A point passing the gate is distinguished '
             'from a paired interval lying wholly below it.', '',
             '| Method | Seed | Tiles | C4 PPL | C4 / dense [95% CI] | Point gate | Upper CI ≤ 1.10 |',
             '|---|---:|---:|---:|---:|---|---|']
    for row in rows:
        assert row['confirmation_choices_sha256'] == digest(choices_path)
        assert row['c4_confirmation_sha256'] == hold['token_sha256']
        assert datetime.fromisoformat(row['started_utc']) > datetime.fromisoformat(choices['created_utc'])
        nll(row, 'wt_secondary', 122)
    for method, seed in expected[1:]:
        row = by[(method, seed)]
        selected = choices['choices'][method]
        assert row['config']['rho'] == selected['nominal_ratio'] and row['tiles'] == selected['tiles']
        assert row['calibration_sha256'] == by[('graph_sensitive' if method == 'cc_sensitive' else 'cc_sensitive', seed)]['calibration_sha256']
        interval = ratio_interval(nll(row, 'c4_confirmation', 128), dnll)
        point = {'method': method, 'seed': seed, 'tiles': row['tiles'],
                 'ppl': row['c4_confirmation']['ppl'], 'to_dense': interval,
                 'point_gate_pass': interval['ppl_ratio'] <= 1.1,
                 'upper_interval_pass': interval['paired_document_95_ci'][1] <= 1.1,
                 'wt_secondary_ppl': row['wt_secondary']['ppl']}
        points.append(point)
        lines.append(f"| {method} | {seed} | {point['tiles']} | {point['ppl']:.4f} | {interval_text(interval)} | "
                     f"{point['point_gate_pass']} | {point['upper_interval_pass']} |")
    for method in ['cc_sensitive', 'graph_sensitive']:
        method_gates[method] = all(p['point_gate_pass'] for p in points if p['method'] == method)
    lines += ['', '## Frozen method comparison', '',
              '| Seed | CC / channel C4 PPL [95% CI] |', '|---|---:|']
    for seed in [3, 4]:
        interval = ratio_interval(nll(by[('cc_sensitive', seed)], 'c4_confirmation', 128),
                                  nll(by[('graph_sensitive', seed)], 'c4_confirmation', 128))
        pairs.append({'seed': seed, **interval})
        lines.append(f'| {seed} | {interval_text(interval)} |')
    ref_tiles = choices['choices']['graph_sensitive']['tiles']
    cc_tiles = choices['choices']['cc_sensitive']['tiles']
    allowance = ref_tiles - cc_tiles if all(method_gates.values()) else None
    lines += ['', f'Both fresh-seed point gates pass: **{method_gates}**.', '',
              f'Additional CC-work allowance at equal clock, applicable only if both pipelines pass: **{allowance} tiles**. '
              'The language-head contribution is 2,358 unchanged tiles. Area, clock and traffic remain separate costs.', '',
              'Each interval uses 10,000 paired document resamples conditional on that fixed calibration pipeline. '
              'It does not give coverage over future calibration seeds, models or multiple tests. '
              'A failed gate is retained; do not retune on these documents and call the new choice confirmed.', '',
              '[Frozen choices](./phase4_confirmation_choices.json) · '
              '[Sampling manifest](./phase4_confirmation.json) · [Raw attempts](./results/phase4_confirmation.jsonl)']
    summary.update(points=points, paired_comparisons=pairs, method_point_gates=method_gates,
                   equal_clock_extra_work_allowance=allowance,
                   choices_sha256=digest(choices_path), holdout_manifest_sha256=digest(hold_path),
                   interval_scope='Paired fresh documents, conditional on each fixed seed; no seed-population coverage.')
    write('phase4_confirmation', summary, lines)


def hybrid():
    expected = [(m, r) for r in [.875, .85, .75] for m in ['graph', 'cc', 'hybrid']]
    rows, summary = load_ledger('hybrid.jsonl', expected,
                               lambda r: (r['config']['mode'], r['config']['rho']))
    by = {(r['config']['mode'], r['config']['rho']): r for r in rows}
    launch = ROOT / 'validation/hybrid_launch.json'
    old_path = RESULTS / 'phase4_curves.jsonl'
    old = [r for r in map(json.loads, old_path.read_text().splitlines()) if r['status'] == 'completed']
    points, comparisons = [], []
    lines = ['# HSP-style mixed-candidate prototype', '',
             'Six new evaluations plus three exact graph-control references, using development seed 0 only. '
             'The mixed solver and both pure restrictions share the same candidates and tile budget. '
             'The expanded CC candidates may use attention before exhausting FC2; this differs from the primary '
             'staged CC curve. None of these outcomes uses the primary fresh confirmation documents.', '',
             '| Budget | Method | WT PPL | C4 PPL | Graph / CC blocks | Calibration proxy |',
             '|---|---|---:|---:|---|---:|']
    for mode, rho in expected:
        row = by[(mode, rho)]
        ref = by[('graph', rho)]
        assert row['launch_sha256'] == digest(launch)
        for field in ['calibration_sha256', 'heldout_sha256', 'validation_sha256']:
            assert row[field] == ref[field]
        assert row['hardware']['tiles'] == ref['hardware']['tiles'] == row['allocation']['tiles']
        nll(row, 'validation', 122)
        nll(row, 'c4_heldout', 64)
        if mode == 'graph':
            assert row['source_ledger_sha256'] == digest(old_path)
        choices = row['allocation']['choices']
        counts = {kind: sum(c['kind'] == kind for c in choices) for kind in ['dense', 'graph', 'cc']}
        point = {'mode': mode, 'rho': rho, 'tiles': row['hardware']['tiles'],
                 'wt_ppl': row['validation']['ppl'], 'c4_ppl': row['c4_heldout']['ppl'],
                 'block_counts': counts, 'proxy': row['allocation']['proxy']}
        points.append(point)
        lines.append(f"| {rho:.1%} | {mode} | {point['wt_ppl']:.4f} | {point['c4_ppl']:.4f} | "
                     f"{counts['graph']} / {counts['cc']} | {point['proxy']:.6f} |")
    lines += ['', '## Paired C4 comparisons', '',
              'Ratios below one favor the first method. Each interval uses 10,000 paired development-document '
              'resamples, conditional on the fixed seed. It is not coverage over future calibration seeds.', '',
              '| Budget | First / second | PPL ratio [95% CI] |', '|---|---|---:|']
    for rho in [.875, .85, .75]:
        staged = next(r for r in old if r['config']['recipe'] == 'cc_sensitive'
                      and r['config']['rho'] == rho and r['config']['seed'] == 0)
        for first, second, a, b in [
            ('hybrid', 'graph', by[('hybrid', rho)], by[('graph', rho)]),
            ('hybrid', 'expanded cc', by[('hybrid', rho)], by[('cc', rho)]),
            ('expanded cc', 'staged cc', by[('cc', rho)], staged),
        ]:
            interval = ratio_interval(nll(a, 'c4_heldout', 64), nll(b, 'c4_heldout', 64))
            comparisons.append({'rho': rho, 'first': first, 'second': second, **interval})
            lines.append(f'| {rho:.1%} | {first} / {second} | {interval_text(interval)} |')
    lines += ['', 'A lower proxy follows from the expanded choice set and is not evidence of improved full-model '
              'quality. This adaptation optimizes tile work; it is not a calibrated routing-aware optimizer. '
              'Selector area is paid globally on any architecture that supports CC, even in graph-pruned layers.', '',
              '[Protocol and HSP attribution](./HYBRID_PROTOCOL.md) · [Frozen allocations](./hybrid_launch.json) · '
              '[Raw attempts](./results/hybrid.jsonl)']
    summary.update(points=points, paired_comparisons=comparisons, launch_sha256=digest(launch),
                   interval_scope='Paired development documents, conditional on seed 0.')
    write('hybrid', summary, lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['second_model', 'alpha', 'confirmation', 'hybrid'])
    args = parser.parse_args()
    {'second_model': second_model, 'alpha': alpha, 'confirmation': confirmation, 'hybrid': hybrid}[args.stage]()
