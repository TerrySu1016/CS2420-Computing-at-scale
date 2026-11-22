"""Replay completed scale evidence, including adverse and nonmonotone trends."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from ccpack.nm_assignment import CONTROLS
from validation.cluster_scale.grouping_gate import paired_interval

DATASETS = ('wikitext_validation', 'c4_development')
EXPECTED = {'opt': {0, 1, 2}, 'qwen2': {4, 5, 6}}


def losses(entry):
    values = np.asarray(entry['window_nll'], dtype=float)
    if (values.ndim != 1 or not len(values) or not np.isfinite(values).all()
            or len(values) != entry['windows']
            or not math.isclose(values.mean(), entry['nll_nats'], abs_tol=1e-10)
            or not math.isclose(math.exp(values.mean()), entry['ppl'], rel_tol=1e-10)):
        raise ValueError('Stored losses do not reproduce PPL/NLL')
    return values


def analyze(records):
    if not records:
        raise ValueError('No completed evidence')
    seen, by_family, rows, trends = set(), {}, [], []
    reference = records[0]
    for record in records:
        config = record['config']
        index = config['model_index']
        if index in seen:
            raise ValueError('Duplicate model: do not select among attempts')
        seen.add(index)
        if record['status'] != 'completed' or config['smoke']:
            raise ValueError('Incomplete/smoke evidence cannot enter a scale curve')
        if tuple(config[k] for k in ('samples', 'length', 'seed', 'width', 'max_windows')) != (128, 2048, 11, 4, 0):
            raise ValueError('Unmatched experiment protocol')
        if record['data']['data_manifest_sha256'] != reference['data']['data_manifest_sha256']:
            raise ValueError('Prepared data mismatch')
        family = record['model']['family']
        if family not in EXPECTED or index not in EXPECTED[family]:
            raise ValueError('Model outside the declared size matrix')
        siblings = by_family.setdefault(family, [])
        if siblings and record['source_sha256'] != siblings[0]['source_sha256']:
            raise ValueError('Within-family scientific source mismatch')
        dtype = config.get('dtype', 'float16')
        if siblings and dtype != siblings[0]['config'].get('dtype', 'float16'):
            raise ValueError('Do not splice floating-point precisions into one scale curve')
        if siblings and record['data'] != siblings[0]['data']:
            raise ValueError('Within-family calibration/evaluation tokens are not identical')
        siblings.append(record)
        for method in CONTROLS:
            endpoint = record['methods'][method]
            if endpoint['status'] != 'completed':
                raise ValueError('Missing completed control')
            for dataset in DATASETS:
                dense = losses(record['dense'][dataset])
                compressed = losses(endpoint['compressed'][dataset])
                if dense.shape != compressed.shape:
                    raise ValueError('Unpaired window losses')
                stats = paired_interval(compressed, dense, 8 if dataset.startswith('wiki') else 1)
                delta = stats['mean_candidate_minus_control_nll']
                if not math.isclose(math.expm1(delta), endpoint['relative_ppl_increase'][dataset], abs_tol=1e-10):
                    raise ValueError('Stored relative PPL does not reproduce')
                rows.append(dict(model_index=index, model=record['model']['model_id'], family=family,
                    parameters=record['actual_parameter_count'], method=method, dataset=dataset, dtype=dtype,
                    dense_ppl=record['dense'][dataset]['ppl'], ppl=endpoint['compressed'][dataset]['ppl'],
                    delta_nll=delta, relative_ppl_percent=100*math.expm1(delta),
                    descriptive_relative_ppl_95_interval=[100*math.expm1(v) for v in stats['descriptive_paired_95_interval']],
                    static_linear_mac_saving_percent=100*record['linear_macs_reduction_including_head']))
    for family, siblings in by_family.items():
        siblings.sort(key=lambda r: r['actual_parameter_count'])
        for method in CONTROLS:
            for dataset in DATASETS:
                deltas = [losses(r['methods'][method]['compressed'][dataset])-losses(r['dense'][dataset]) for r in siblings]
                comparisons = []
                for pos in range(1, len(siblings)):
                    stats = paired_interval(deltas[pos], deltas[pos-1], 8 if dataset.startswith('wiki') else 1)
                    comparisons.append(dict(smaller=siblings[pos-1]['model']['model_id'],
                        larger=siblings[pos]['model']['model_id'],
                        change_in_compression_penalty_nats=stats['mean_candidate_minus_control_nll'],
                        descriptive_paired_95_interval=stats['descriptive_paired_95_interval']))
                complete = {r['config']['model_index'] for r in siblings} == EXPECTED[family]
                trends.append(dict(family=family, method=method, dataset=dataset,
                    complete_three_size_curve=complete,
                    monotone_nonincreasing_observed_penalty=(all(c['change_in_compression_penalty_nats'] <= 0 for c in comparisons) if complete else None),
                    adjacent_size_comparisons=comparisons))
    return dict(rows=rows, trends=trends, completed_model_indices=sorted(seen),
        missing_model_indices=sorted(set.union(*EXPECTED.values())-seen),
        independent_confirmation=False, hardware_speedup_measured=False,
        interpretation='Exploratory within-family compression loss; one calibration seed; no causal scaling law')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--records', nargs='+', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    paths = [Path(p) for p in args.records]
    summary = analyze([json.loads(p.read_text(encoding='utf-8')) for p in paths])
    summary['evidence_sha256'] = {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    (output/'summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    lines = ['# One-shot FFN-output compression: scale characterization', '',
        'All completed established-control endpoints are included. Missing model indices: '
        + str(summary['missing_model_indices']) + '. No result is imputed.', '',
        'One calibration seed, development data, identical within-family tokens and scientific source hashes.',
        'Uniform 3:4 FFN output support, one LS fit, zero gradient updates; all other weights remain dense.',
        'Intervals describe paired evaluation windows, not variation over calibration seeds.', '',
        '| Model | Precision | Method | Dataset | Dense PPL | Compressed PPL | Change (95% descriptive interval) |',
        '|---|---|---|---|---:|---:|---:|']
    for row in sorted(summary['rows'], key=lambda r:(r['model_index'],r['method'],r['dataset'])):
        low, high = row['descriptive_relative_ppl_95_interval']
        lines.append(f'| {row["model"]} | {row["dtype"]} | {row["method"]} | {row["dataset"]} | {row["dense_ppl"]:.4f} | '
            f'{row["ppl"]:.4f} | {row["relative_ppl_percent"]:+.3f}% [{low:+.3f}, {high:+.3f}] |')
    lines += ['', '## Within-family changes in compression penalty', '',
        'Negative differences support lower compression loss in the larger model. These paired',
        'differences subtract each model\'s dense loss first; raw dense PPL improvements do not count.', '',
        '| Method | Dataset | Smaller -> larger | Change in penalty (nats/token) | Descriptive 95% interval |',
        '|---|---|---|---:|---:|']
    for trend in summary['trends']:
        for comp in trend['adjacent_size_comparisons']:
            low, high = comp['descriptive_paired_95_interval']
            lines.append(f'| {trend["method"]} | {trend["dataset"]} | {comp["smaller"]} -> {comp["larger"]} | '
                f'{comp["change_in_compression_penalty_nats"]:+.6f} | [{low:+.6f}, {high:+.6f}] |')
    lines += ['', '## Observed three-size monotonicity', '',
        '| Family | Method | Dataset | Complete curve | Penalty never increases |',
        '|---|---|---|---|---|']
    for trend in summary['trends']:
        lines.append(f'| {trend["family"]} | {trend["method"]} | {trend["dataset"]} | '
            f'{trend["complete_three_size_curve"]} | {trend["monotone_nonincreasing_observed_penalty"]} |')
    lines += ['', '## Interpretation limits', '',
        '- Do not compare raw PPL across families or claim a causal parameter-count effect.',
        '- All specified sizes must complete before assessing an observed three-size trend.',
        '- Point-estimate monotonicity does not establish a monotonic scaling law.',
        '  Inspect the paired adjacent-size intervals, including those crossing zero.',
        '- A favorable trend is neither a novel method nor a cost-matched hardware win.',
        '- Dense reference kernels were used: no GPU speedup is measured.',
        '- Earlier OBS grouping candidates failed their gate; this scale study does not promote them.',
        '- Full precision, source/token identities, raw window losses and actual GPU are in the input records.', '']
    lines += ['Historical Qwen records contain a stale descriptive `gated: false` flag.',
        'The actual models use gated MLPs; all linear MACs were counted from instantiated',
        'modules. See the [metadata erratum](../../cluster_scale/CATALOG_METADATA_ERRATUM.md).', '']
    (output/'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ('completed_model_indices','missing_model_indices')}))


if __name__ == '__main__':
    main()
