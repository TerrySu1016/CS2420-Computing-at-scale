"""Validate the entire declared follow-up, including unfavorable controls."""
import json
import math
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from validation.prepare_phase3 import digest
from validation.summarize_phase4_extensions import nll, ratio_interval, interval_text

RESULTS = ROOT / 'validation/results'
AREA = 1.04335206251


def read(name):
    return [json.loads(s) for s in (RESULTS / (name + '.jsonl')).read_text().splitlines()]


def finished(name):
    return [r for r in read(name) if r['status'] == 'completed']


def key(row):
    return tuple(row['config'][k] for k in ['model', 'mode', 'rho', 'seed', 'variant'])


def quality(row):
    return {s: row[s]['ppl'] for s in ['validation', 'c4_heldout']}


def frontier(rows, dense, dense_tiles, label):
    grouped = {}
    for row in rows:
        grouped.setdefault(row['config']['rho'], {})[row['config']['seed']] = row
    out = []
    for threshold in [1.05, 1.10]:
        eligible = []
        for rho, seeds in grouped.items():
            assert set(seeds) == {0, 1, 2}, (label, rho)
            if all(seeds[s][split]['ppl'] <= threshold * dense[split]['ppl']
                   for s in seeds for split in ['validation', 'c4_heldout']):
                costs = [seeds[s]['hardware']['tiles'] for s in sorted(seeds)]
                eligible.append({'rho': rho, 'tiles': max(costs), 'seed_tiles': costs, 'dense_fallback': False})
        eligible.append({'rho': 1., 'tiles': dense_tiles, 'seed_tiles': [dense_tiles] * 3, 'dense_fallback': True})
        best = min(eligible, key=lambda r: (r['tiles'], -r['rho']))
        out.append({'method': label, 'threshold': threshold, 'tested_ratios': sorted(grouped), **best})
    return out


def main():
    launch = ROOT / 'validation/compaction_followup_launch.json'
    frozen = json.loads(launch.read_text())
    expected = set()
    for plan in frozen['plans']:
        c = plan['config']
        for variant in (['parent'] if c['mode'] == 'graph' else ['parent', 'compact']):
            expected.add(tuple(c[k] for k in ['model', 'mode', 'rho', 'seed']) + (variant,))
    attempts = read('compaction_followup')
    rows = [r for r in attempts if r['status'] == 'completed']
    assert len(rows) == len(expected) == 51 and {key(r) for r in rows} == expected
    by = {key(r): r for r in rows}
    for row in rows:
        assert row['launch_sha256'] == digest(launch)
        for name, sha in row['source_sha256'].items():
            assert digest(ROOT / 'validation/source_snapshots' / (sha + Path(name).suffix)) == sha
        if row.get('record_type') == 'explicit_historical_reuse':
            assert digest(ROOT / row['source_ledger']) == row['source_ledger_sha256']
        nll(row, 'validation', 122)
        nll(row, 'c4_heldout', 64)
    mild = finished('followup350_mild') + finished('followup350_bracket')
    assert len(mild) == 18
    assert {(r['config']['rho'], r['config']['seed']) for r in mild} == {
        (rho, seed) for rho in [.91, .925, .93, .935, .94, .95] for seed in [0, 1, 2]}
    for row in mild:
        nll(row, 'validation', 122)
        nll(row, 'c4_heldout', 64)
        for name, sha in row['source_sha256'].items():
            assert digest(ROOT / 'validation/source_snapshots' / (sha + Path(name).suffix)) == sha
    for name in ['followup350_mild', 'followup350_bracket']:
        manifest = json.loads((ROOT / 'validation' / (name + '_launch.json')).read_text())
        for row in finished(name):
            assert row['config'] in manifest['plans']
            assert datetime.fromisoformat(row['started_utc']) > datetime.fromisoformat(manifest['created_utc'])
    d125 = next(r for r in finished('phase3') if r['config']['recipe'] == 'dense')
    d350 = next(r for r in finished('opt350_phase4') if r['config']['recipe'] == 'dense')
    for row in rows + mild:
        ref = d125 if row['config'].get('model') == 'opt125' else d350
        assert row['heldout_sha256'] == ref['heldout_sha256']
        assert row['validation_sha256'] == ref['validation_sha256']
    compaction = []
    for row in rows:
        if row['config']['variant'] != 'compact':
            continue
        model, mode, rho, seed, _ = key(row)
        parent = by[(model, mode, rho, seed, 'parent')]
        assert row['equivalence_gate_passed']
        assert all(abs(math.log(v)) <= .001 for v in row['ppl_ratios_to_parent'].values())
        assert parent['hardware']['tiles'] - row['hardware']['tiles'] == row['removed_fc1_tiles']
        assert row['removed_fc1_tiles'] == sum(c['removed_fc1_tiles'] for c in row['compact_layers'])
        assert row['calibration_logit_check']['relative_l2'] <= .002
        for layer in row['compact_layers']:
            assert layer['packed_values_unchanged'] and layer['selector_original_inputs_unchanged']
            assert len(layer['original_input_indices']) == layer['width']
            assert sorted(v for g in layer['groups'] for v in g) == list(range(layer['width']))
        compaction.append({'config': row['config'], 'parent_tiles': parent['hardware']['tiles'],
                           'tiles': row['hardware']['tiles'], 'removed_tiles': row['removed_fc1_tiles'],
                           'removed_producers': sum(c['removed_producers'] for c in row['compact_layers']),
                           'quality': quality(row), 'ppl_ratios_to_parent': row['ppl_ratios_to_parent'],
                           'logit_relative_l2': row['calibration_logit_check']['relative_l2']})
    comparisons = []
    for rho in [.875, .85, .75]:
        for second in ['graph', 'cc']:
            first = [by[('opt125', 'hybrid', rho, s, 'parent')] for s in [0, 1, 2]]
            other = [by[('opt125', second, rho, s, 'parent')] for s in [0, 1, 2]]
            for seed in [0, 1, 2]:
                for field in ['calibration_sha256', 'validation_sha256', 'heldout_sha256']:
                    assert first[seed][field] == other[seed][field]
                assert first[seed]['hardware']['tiles'] == other[seed]['hardware']['tiles']
            interval = ratio_interval(np.mean([nll(r, 'c4_heldout', 64) for r in first], axis=0),
                                      np.mean([nll(r, 'c4_heldout', 64) for r in other], axis=0))
            comparisons.append({'rho': rho, 'first': 'hybrid', 'second': second,
                                'c4_fixed_seed_average': interval,
                                'seed_wins_both_datasets': [all(first[s][split]['ppl'] < other[s][split]['ppl']
                                    for split in ['validation', 'c4_heldout']) for s in [0, 1, 2]],
                                'wt_ppl_ratios': [first[s]['validation']['ppl'] / other[s]['validation']['ppl'] for s in [0, 1, 2]],
                                'c4_ppl_ratios': [first[s]['c4_heldout']['ppl'] / other[s]['c4_heldout']['ppl'] for s in [0, 1, 2]]})
    g125 = [r for name in ['phase4_curves', 'phase4_refined'] for r in finished(name)
            if r['config']['recipe'] == 'graph_sensitive']
    g350 = [r for r in finished('opt350_refined') + mild if r['config']['recipe'] == 'graph_sensitive']
    c350 = [r for r in finished('opt350_refined') if r['config']['recipe'] == 'cc_sensitive']
    frontiers = {'opt125': frontier(g125, d125, 5184, 'graph'),
                 'opt350': frontier(g350, d350, 18432, 'graph') + frontier(c350, d350, 18432, 'cc_parent')}
    for model, dense, tiles in [('opt125', d125, 5184), ('opt350', d350, 18432)]:
        for mode in (['cc', 'hybrid'] if model == 'opt125' else ['cc']):
            for variant in (['parent', 'compact'] if model == 'opt125' else ['compact']):
                selected = [r for r in rows if r['config']['model'] == model and r['config']['mode'] == mode
                            and r['config']['variant'] == variant]
                frontiers[model] += frontier(selected, dense, tiles, mode + '_' + variant)
    payoffs = []
    for model, entries in frontiers.items():
        unchanged = 2358 if model == 'opt125' else 1636
        for entry in entries:
            if entry['method'] == 'graph':
                continue
            ref = next(r for r in entries if r['method'] == 'graph' and r['threshold'] == entry['threshold'])
            area = 1. if entry['dense_fallback'] else AREA
            payoffs.append({'model': model, **entry, 'graph_rho': ref['rho'], 'graph_tiles': ref['tiles'],
                            'unchanged_linear_tiles': unchanged, 'global_area_ratio': area,
                            'equal_pe_extra_work_allowance': ref['tiles'] - entry['tiles'],
                            'equal_area_extra_work_allowance': (ref['tiles'] + unchanged) / area - (entry['tiles'] + unchanged),
                            'zero_extra_stall_equal_area_ratio': (ref['tiles'] + unchanged) / (entry['tiles'] + unchanged) / area})
    sources = ['compaction_followup.jsonl', 'followup350_mild.jsonl', 'followup350_bracket.jsonl', 'phase3.jsonl', 'phase4_curves.jsonl',
               'phase4_refined.jsonl', 'opt350_refined.jsonl', 'opt350_phase4.jsonl', 'fp_broadcast_summary.json']
    summary = {'complete': True, 'declared_completed_rows': len(rows) + len(mild),
               'new_evaluations': sum(r.get('record_type') != 'explicit_historical_reuse' for r in rows) + len(mild),
               'historical_references': sum(r.get('record_type') == 'explicit_historical_reuse' for r in rows),
               'retained_execution_failures': sum(r['status'] == 'failed' for r in attempts + read('followup350_mild') + read('followup350_bracket')),
               'compaction_points': compaction, 'hybrid_comparisons': comparisons,
               'frontiers': frontiers, 'payoff_screen': payoffs,
               'source_sha256': {str((RESULTS / name).relative_to(ROOT)): digest(RESULTS / name) for name in sources},
               'summary_source_sha256': digest(Path(__file__)),
               'pinned_model_assets_verified_sha256': digest(RESULTS / 'followup_model_assets_verified.json'),
               'checkpoint_revisions': {
                   'opt125': json.loads((ROOT / 'validation/assets_manifest.json').read_text())['model_revision'],
                   'opt350': json.loads((ROOT / 'validation/phase4_assets.json').read_text())['opt350m_revision']},
               'scope': 'Adaptive development; all declared seeds/budgets, no fresh confirmation or measured speedup.'}
    lines = ['# Follow-up: physical producer compaction and robust mixed choices', '',
             f"Completed **{summary['new_evaluations']} new full PPL evaluations** plus "
             f"**{summary['historical_references']} exact historical references**. "
             'All declared configurations are present. This is adaptive development on the existing WT/C4 '
             'data; the Phase 4 fresh confirmation set was not consulted. Earlier reports remain historical snapshots.', '',
             f"Retained execution failures: **{summary['retained_execution_failures']}**. "
             'The bracket-control child for seed 0 at 93.5% exited with native code 0xC0000409 before '
             'producing log output or a quality record. Its cause is unconfirmed. The identical configuration '
             'and frozen numerical sources were retried; the failed attempt remains in the ledger and '
             'does not count as an additional replicate or a model-quality failure.', '',
             '## Physical compaction: implementation and numerical checks', '',
             'FC1 rows/bias and FC2 columns are physically reduced. Groups and selectors are remapped to the '
             'same original inputs; packed values are unchanged. The pass uses selected support, including '
             'selected zero values, with no magnitude threshold. It is established dead-feature elimination.', '',
             'For the surviving-coordinate selector S, the packed FC2 matrix satisfies W2 = W2 Sᵀ S. '
             'Because the OPT FFN activation φ is pointwise, '
             '`W2 φ(W1 x + b1) + b2 = (W2 Sᵀ) φ(S W1 x + S b1) + b2` '
             'in exact arithmetic. This is a statement about identically zero columns of the modified '
             'weight matrix, not an assumption that a calibration-inactive feature stays inactive forever.', '',
             f"All **{len(compaction)}** full-model compaction points pass the prespecified numerical gate. "
             f"Maximum calibration-logit relative L2 error: **{max(p['logit_relative_l2'] for p in compaction):.6g}**. "
             f"Largest absolute full-PPL log ratio: **{max(abs(math.log(v)) for p in compaction for v in p['ppl_ratios_to_parent'].values()):.6g}** "
             '(limit 0.001). This supports negligible numerical change in these evaluations, not bitwise CUDA identity.', '',
             '| Model | Method | Nominal budget | Seed | Parent → compact tiles | Removed producers | WT PPL | C4 PPL |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for point in compaction:
        c = point['config']
        lines.append(f"| {c['model']} | {c['mode']} | {c['rho']:.1%} | {c['seed']} | "
                     f"{point['parent_tiles']} → {point['tiles']} | {point['removed_producers']} | "
                     f"{point['quality']['validation']:.4f} | {point['quality']['c4_heldout']:.4f} |")
    lines += ['', '## Mixed choice: same-solver, same-work parent controls', '',
              'The existing HSP-style candidate generator and quadratic sensitivity proxy are unchanged. '
              'At each budget, each method has its own calibration sensitivity and the same solver. '
              'A block chooses graph narrowing or CC; within-block combinations are not searched.', '',
              '| Budget | Method | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |',
              '|---:|---|---|---|']
    for rho in [.875, .85, .75]:
        for mode in ['graph', 'cc', 'hybrid']:
            group = [by[('opt125', mode, rho, s, 'parent')] for s in [0, 1, 2]]
            lines.append(f"| {rho:.1%} | {mode} | " + ' / '.join(f"{r['validation']['ppl']:.4f}" for r in group) +
                         ' | ' + ' / '.join(f"{r['c4_heldout']['ppl']:.4f}" for r in group) + ' |')
    lines += ['', '| Budget | Comparison | Wins on both datasets, seeds 0 / 1 / 2 | Paired C4 ratio [95% CI] |',
              '|---:|---|---|---:|']
    for point in comparisons:
        lines.append(f"| {point['rho']:.1%} | hybrid / {point['second']} | " +
                     ' / '.join(str(v) for v in point['seed_wins_both_datasets']) +
                     f" | {interval_text(point['c4_fixed_seed_average'])} |")
    lines += ['', 'C4 intervals average the three fixed pipelines within each document, then use 10,000 '
              'paired document resamples. They do not provide future-seed coverage or multiplicity control. '
              'All per-seed ratios are in the machine-readable summary.', '',
              '## Stronger OPT-350M mild graph baseline', '',
              '| Nominal budget | Tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |',
              '|---:|---:|---|---|']
    for rho in [.95, .94, .935, .93, .925, .91, .9, .875, .85]:
        group = sorted([r for r in g350 if r['config']['rho'] == rho], key=lambda r: r['config']['seed'])
        assert len(group) == 3
        lines.append(f"| {rho:.1%} | {group[0]['hardware']['tiles']} | " +
                     ' / '.join(f"{r['validation']['ppl']:.4f}" for r in group) + ' | ' +
                     ' / '.join(f"{r['c4_heldout']['ppl']:.4f}" for r in group) + ' |')
    lines += ['', '## Same-quality cost screens', '',
              'A gate requires every calibration seed to pass on both datasets. The cost of a qualifying '
              'configuration is the largest actual tile count among its three seeds. Graph uses its full '
              'available grid, including the new mild 350M controls. These are measured-grid frontiers, '
              'not continuous optima. A dense fallback requires no selector-equipped architecture.', '',
              f"Dense references (WT / C4 PPL): OPT-125M **{d125['validation']['ppl']:.6f} / "
              f"{d125['c4_heldout']['ppl']:.6f}**; OPT-350M **{d350['validation']['ppl']:.6f} / "
              f"{d350['c4_heldout']['ppl']:.6f}**. Gates use the full-precision recorded values, not rounded table entries.", '',
              '| Model | PPL gate | Method | Selected budget | Worst-seed tiles | Graph tiles | Extra work allowed, same PE count | Extra work allowed, area screen | Area-screen ratio |',
              '|---|---:|---|---:|---:|---:|---:|---:|---:|']
    for p in payoffs:
        lines.append(f"| {p['model']} | +{p['threshold']-1:.0%} | {p['method']} | {p['rho']:.1%} | "
                     f"{p['tiles']} | {p['graph_tiles']} | {p['equal_pe_extra_work_allowance']} | "
                     f"{p['equal_area_extra_work_allowance']:.2f} | {p['zero_extra_stall_equal_area_ratio']:.5f} |")
    lines += ['', 'The area screen applies the integrated 16-receiver alpha-2 macro ratio 1.04335206251 '
              'globally, including graph-selected layers, and includes unchanged head/projection work. '
              'It assumes continuously scalable compute throughput and equal clocks, and excludes unknown '
              'additional delivery stalls. A ratio above one is conditional headroom, not measured speedup. '
              'Memory, full-array input scheduling, nonlinear operations, physical design and actual throughput '
              'still need validation. A negative allowance fails this hardware-payoff screen even if PPL improves.', '',
              '## What this can establish', '',
              '- Quality improvements must be stated against both matched pure restrictions and with their seed exceptions.',
              '- A support-preserving compiler pass can remove genuine producer work; it does not invent a new pruning method.',
              '- A smaller tile count is useful only if the saved work covers globally provisioned hardware and input delivery.',
              '- Generic hybrid selection, channel permutation, LS recovery and dead-feature elimination are prior ideas. '
              'Any contribution here must be the verified CC-specific tradeoff and implementation evidence.', '',
              '## Reproduction', '',
              'Use the pinned validation environment and model/calibration caches documented in '
              '[the validation README](./README.md). The old Phase 4 sources and ledgers are unchanged. '
              'Run the following serially with the validation environment\'s Python; completed configurations '
              'are verified/reused rather than counted again. Frozen launch hashes reject altered experimental sources.', '',
              '```text',
              'python validation/test_producer_compaction.py',
              'python validation/run_followup350_mild_suite.py',
              'python validation/run_compaction_followup_suite.py',
              'python validation/run_followup350_bracket_suite.py',
              'python validation/summarize_compaction_followup.py',
              'python validation/plot_compaction_followup.py',
              '```', '',
              'The [compiler pass](../ccpack/producer_compaction.py) and '
              '[pipeline runner](./run_compaction_followup.py) implement the new graph and its checks. '
              'The parent mixed-quality comparison is at matched work before compaction; after compaction, '
              'the two methods can save different work. Compare those final pipelines with the actual '
              'cost/quality frontier, not by calling their nominal budgets identical hardware cost.', '',
              '[Frozen protocol](./FOLLOWUP_COMPACTION_PROTOCOL.md) · '
              '[Compaction raw records](./results/compaction_followup.jsonl) · '
              '[Stronger baseline raw records](./results/followup350_mild.jsonl) · '
              '[Adaptive frontier refinement](./FOLLOWUP350_BRACKET_PROTOCOL.md) · '
              '[Refinement raw records](./results/followup350_bracket.jsonl) · '
              '[Machine-readable summary](./results/compaction_followup_summary.json)']
    (RESULTS / 'compaction_followup_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    (ROOT / 'validation/COMPACTION_FOLLOWUP_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Validated follow-up:', summary['new_evaluations'], 'new,', summary['historical_references'], 'references')
    for p in payoffs:
        if p['threshold'] == 1.1:
            print(p['model'], p['method'], p['tiles'], p['graph_tiles'], p['zero_extra_stall_equal_area_ratio'])


if __name__ == '__main__':
    main()
