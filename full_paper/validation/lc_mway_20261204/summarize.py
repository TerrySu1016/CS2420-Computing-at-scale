"""Audit raw losses and report every completed/failed group-size setting."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from validation.lc_20261201.summarize import interval


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='C:/CCResearch/lc_mway_20261204')
    args = parser.parse_args(); out = Path(args.output)
    old = json.loads((ROOT/'validation/results/lc_20261201/summary.json').read_text())
    dense = {r['model']: r for r in old['records'] if r['method'] == 'dense' and r['seed'] == 0}
    sources, raw, states = {}, {}, []
    for path in sorted(out.glob('opt*_lc_a*_r*_s*.json')):
        if '.previous.' in path.name:
            continue
        d = json.loads(path.read_text())
        states.append(dict(file=path.name, config=d['config'], status=d['status'], error=d.get('error')))
        if d['status'] != 'completed':
            continue
        c = d['config']; key = (c['model'], c['rho'], c['seed'], c['max_group'])
        for corpus in ('validation', 'c4_heldout'):
            e = d[corpus]
            assert math.isclose(math.exp(float(np.mean(e['window_nll']))), e['ppl'], rel_tol=1e-10)
            assert e['windows'] == len(e['window_nll'])
        raw[key] = d; sources[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    rows = []
    for key, d in sorted(raw.items()):
        model, rho, seed, size = key
        baseline = dense[model]
        wt = d['validation']['ppl']; c4 = d['c4_heldout']['ppl']
        row = {**d['config'], 'wt_ppl': wt, 'c4_ppl': c4,
               'wt_delta_pct': 100*(wt/baseline['wt_ppl']-1),
               'c4_delta_pct': 100*(c4/baseline['c4_ppl']-1),
               'tiles': d['hardware']['tiles'], 'hardware_counts': d['hardware'],
               'compression_seconds': d['compression_seconds'],
               'evaluation_seconds': d['validation']['evaluation_seconds']+d['c4_heldout']['evaluation_seconds'],
               'peak_allocated_MiB': d['peak_allocated_MiB'],
               'fallback_rows': sum(r['fallback_rows'] for r in d['layers']),
               'dense_reference_source': baseline['source']}
        row['both_gates_pass'] = row['wt_delta_pct'] <= 10 and row['c4_delta_pct'] <= 10
        pair = raw.get((model, rho, seed, 2))
        if pair is not None:
            assert d['allocation'] == pair['allocation']
            for field in ('calibration_sha256', 'heldout_sha256', 'validation_sha256'):
                assert d[field] == pair[field]
            comparisons = {}
            for corpus, block in (('validation', 4), ('c4_heldout', 1)):
                delta = np.asarray(d[corpus]['window_nll'])-np.asarray(pair[corpus]['window_nll'])
                comparisons[corpus] = dict(ppl_ratio=float(np.exp(delta.mean())), ci95=interval(delta, block))
            row['versus_two_columns'] = comparisons
        rows.append(row)
    report = ['# LC group-size experiments', '',
              'Fixed-scale one-shot LC; development screening, no retraining. All rows use explicit FP16 prefix arithmetic.', '',
              '| Model | Block retention | Seed | Maximum group | WT PPL | C4 PPL | Both +10% gates |',
              '|---|---:|---:|---:|---:|---:|---|']
    for r in rows:
        report.append(f"| OPT-{r['model']} | {100*r['rho']:g}% | {r['seed']} | {r['max_group']} | {r['wt_ppl']:.4f} | {r['c4_ppl']:.4f} | {'pass' if r['both_gates_pass'] else 'fail'} |")
    report += ['', '## Paired contrasts against two-column LC', '',
               'Ratios below one favor the larger group. Intervals use 5,000 paired resamples: four-window circular blocks for WikiText and documents for C4, conditional on the calibration seed. No multiple-testing correction.', '',
               '| Model / retention / seed / group | WT PPL ratio [95% CI] | C4 PPL ratio [95% CI] |', '|---|---:|---:|']
    for r in rows:
        if r['max_group'] == 2 or 'versus_two_columns' not in r:
            continue
        cells = []
        for corpus in ('validation', 'c4_heldout'):
            c = r['versus_two_columns'][corpus]
            cells.append(f"{c['ppl_ratio']:.4f} [{c['ci95'][0]:.4f}, {c['ci95'][1]:.4f}]")
        report.append(f"| {r['model']} / {100*r['rho']:g}% / {r['seed']} / {r['max_group']} | {' | '.join(cells)} |")
    report += ['', '## Analytical candidate-bank cost', '',
               'These are counts for compressed operators, not synthesized areas or measured array speedups. All methods have the same allocated tiles at a given model/seed/budget. The full prefix bank includes unused-by-some-rows streams; physical pruning of globally unused streams is not implemented.', '',
               '| Model / retention / seed / group | Tiles | Direction bits | Pre-adds / token | Maximum dependent pre-add stages |', '|---|---:|---:|---:|---:|']
    for r in rows:
        h = r['hardware_counts']; c = h['compressed_operator_cost_counts']
        report.append(f"| {r['model']} / {100*r['rho']:g}% / {r['seed']} / {r['max_group']} | {h['tiles']} | {c['direction_bits_minimum']:,} | {c['prefix_adds_per_token']:,} | {h['max_preadd_dependent_stages']} |")
    report += ['', '## Interpretation limits', '',
               'The tested dictionary contains axes and full signed sums, with a fixed scale of one. A negative outcome would rule out this specified extension under these grouping/budget settings, not every possible multi-column LC algorithm. Different group sizes use size-specific partitions and a greedy partial-group selector. The g=2 control delegates to the original implementation exactly.', '',
               'GPU evaluation time is a reference-implementation cost. It must not be reported as systolic-array speedup. The earlier 48-PE g=2 physical measurements do not validate g=4 or g=8 circuitry.', '',
               '## Execution state', '', '```json', json.dumps(states, indent=2), '```']
    result = dict(updated_utc=datetime.now(timezone.utc).isoformat(), rows=rows, states=states,
                  source_sha256=sources, raw_corpus_values_replayed=2*len(rows))
    (out/'summary.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    (out/'REPORT.md').write_text('\n'.join(report)+'\n', encoding='utf-8')
    print(json.dumps({'completed': len(rows), 'states': states}, indent=2))


if __name__ == '__main__':
    main()
