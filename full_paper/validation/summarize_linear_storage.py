"""Specified FP16 linear-weight format at verified same-quality frontiers.

This is a CPU-only size calculation, not an implemented checkpoint encoder or a
memory-traffic measurement. It does not run a model or alter a selected budget.
"""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'validation/results'
METHODS = ['graph_sensitive', 'cc_sensitive']
FAMILIES = ['self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj',
            'self_attn.out_proj', 'fc1', 'fc2']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    return [r for s in path.read_text(encoding='utf8').splitlines()
            if (r := json.loads(s))['status'] == 'completed']


def shape(config, family):
    h, f = config['hidden_size'], config['ffn_dim']
    return (f, h) if family == 'fc1' else (h, f) if family == 'fc2' else (h, h)


def encoding(config, method, record, expected_tiles):
    h, f, depth = config['hidden_size'], config['ffn_dim'], config['num_hidden_layers']
    embed = config['word_embed_proj_dim']
    common_values = config['vocab_size'] * embed + (2 * h * embed if embed != h else 0)
    operators = depth * 6 + 1 + (2 if embed != h else 0)
    result = dict(block_values=0, common_linear_values=common_values,
                  header_bits=97 * operators, permutation_bits=0, group_length_bits=0,
                  compact_selector_bits=0, fixed_selector_bits=0, packed_operators=0)
    actual_tiles = 0
    widths = [f] * depth if record is None else record.get('allocation')
    counts = None
    if method == 'cc_sensitive' and record is not None:
        counts = record.get('allocation')
        if counts is None:
            counts = {p['key']: p['packed_shape'][1] for p in record['hardware']['layers']}
        assert set(counts) == {f'{i}.{family}' for i in range(depth) for family in FAMILIES}
    for i in range(depth):
        for family in FAMILIES:
            m, n = shape(config, family)
            if method == 'graph_sensitive':
                width = widths[str(i)] if isinstance(widths, dict) else widths[i]
                if family == 'fc1':
                    m = width
                elif family == 'fc2':
                    n = width
                g = n
            else:
                g = n if record is None else counts[f'{i}.{family}']
                assert n // 2 <= g <= n
            assert m % 128 == n % 128 == g % 128 == 0
            actual_tiles += math.ceil(m / 128) * math.ceil(g / 128)
            result['block_values'] += m * g
            if method == 'cc_sensitive' and g < n:
                # Alpha 2: n-g pairs, 2g-n singletons. A full permutation and
                # one length bit per group specify all original coordinates.
                result['packed_operators'] += 1
                result['permutation_bits'] += n * math.ceil(math.log2(n))
                result['group_length_bits'] += g
                result['compact_selector_bits'] += m * (n - g)
                result['fixed_selector_bits'] += m * g
    assert actual_tiles == expected_tiles
    assert result['block_values'] == actual_tiles * 128 * 128
    result['value_bits'] = 16 * (result['block_values'] + common_values)
    shared = (result['value_bits'] + result['header_bits'] + result['permutation_bits']
              + result['group_length_bits'])
    for label in ['compact', 'fixed']:
        result[f'{label}_bits'] = shared + result[f'{label}_selector_bits']
        result[f'{label}_bytes'] = (result[f'{label}_bits'] + 7) // 8
    return result


def main():
    points, comparisons, sources = [], [], {str(Path(__file__).relative_to(ROOT)): digest(Path(__file__))}
    specifications = [
        ('OPT-125M', 'opt-125m', 'phase4_refined_summary.json', ['phase4_curves.jsonl', 'phase4_refined.jsonl'], 'nominal_ratio'),
        ('OPT-350M', 'opt-350m', 'opt350_refined_summary.json', ['opt350_refined.jsonl'], 'rho'),
    ]
    for label, model, summary_name, ledger_names, ratio_key in specifications:
        summary_path = R / summary_name
        summary = json.loads(summary_path.read_text(encoding='utf8'))
        assert summary['complete']
        config_path = ROOT / f'.cache/proposalc/{model}/config.json'
        config = json.loads(config_path.read_text())
        records = [r for name in ledger_names for r in rows(R / name)]
        for path in [summary_path, config_path, *(R / n for n in ledger_names)]:
            sources[str(path.relative_to(ROOT))] = digest(path)
        for frontier in summary['matched_quality_frontiers']:
            if frontier['criterion'] != 'both':
                continue
            tol = frontier['ppl_tolerance']
            selected_points = {}
            for method in METHODS:
                choice = frontier['selected'][method]
                rho = choice[ratio_key]
                selected_points[method] = []
                for seed in range(3):
                    record = None if rho == 1. else next(r for r in records
                        if r['config']['recipe'] == method and r['config']['rho'] == rho
                        and r['config']['seed'] == seed)
                    p = dict(model=label, method=method, seed=seed, ppl_tolerance=tol,
                             rho=rho, tiles=choice['tiles'], **encoding(config, method, record, choice['tiles']))
                    points.append(p)
                    selected_points[method].append(p)
            graph, cc = selected_points['graph_sensitive'], selected_points['cc_sensitive']
            assert len({p['compact_bytes'] for p in graph}) == 1
            comparisons.append({
                'model': label, 'ppl_tolerance': tol,
                'graph_bytes': graph[0]['compact_bytes'],
                'cc_compact_bytes_range': [min(p['compact_bytes'] for p in cc), max(p['compact_bytes'] for p in cc)],
                'cc_fixed_bytes_range': [min(p['fixed_bytes'] for p in cc), max(p['fixed_bytes'] for p in cc)],
                'graph_to_cc_compact_byte_ratio_range': sorted([
                    graph[0]['compact_bytes'] / max(p['compact_bytes'] for p in cc),
                    graph[0]['compact_bytes'] / min(p['compact_bytes'] for p in cc)]),
            })
    lines = [
        '# FP16 linear-weight encoding at the measured quality frontiers', '',
        'This is a CPU-only size calculation for a fully stated format. It does not implement '
        'a checkpoint encoder, measure memory traffic, or change model quality and tile counts. '
        'The selected budgets are exactly the all-seed, both-dataset development frontiers.', '',
        '## Format contract', '',
        '- Every stored value uses 16 bits. The tied vocabulary matrix is counted once; '
        'OPT-350M input/output projection matrices are also counted.',
        '- Every linear operator has three 32-bit dimensions (m, n, g) and a one-bit packed flag. '
        'These equal-size headers are included for both methods.',
        '- A packed alpha-2 operator stores m × g values, a permutation of all n original '
        'input indices using n × ceil(log2(n)) bits, and one singleton/pair flag per group.',
        '- Compact row selectors use m × (n-g) bits: one per pair and row, none for singletons. '
        'The fixed-selector alternative reserves m × g bits for each packed operator.',
        '- Dense and physically narrowed graph operators need no permutation or selector '
        'stream. An entirely dense fallback uses the dense format.',
        '- All streams are ideally bit-packed; only the final partial byte is rounded. '
        'Real alignment, padding and decoding costs are not modeled. Biases, normalization '
        'parameters, positional embeddings and non-parameter state are excluded; this is '
        'not a total checkpoint or working-memory measurement.', '',
        'All block shapes are independently re-counted and must match the selected integer '
        'tile budgets. Ranges preserve the three calibration pipelines, whose mapping metadata '
        'can differ. No most-favorable seed is selected.', '',
        '| Model | PPL limit | Channel MiB | CC compact MiB range | CC fixed-selector MiB range | '
        'Channel / CC compact bytes |', '|---|---:|---:|---:|---:|---:|',
    ]
    for p in comparisons:
        compact = '–'.join(f'{x / 2**20:.4f}' for x in p['cc_compact_bytes_range'])
        fixed = '–'.join(f'{x / 2**20:.4f}' for x in p['cc_fixed_bytes_range'])
        ratios = '–'.join(f'{x:.5f}' for x in p['graph_to_cc_compact_byte_ratio_range'])
        lines.append(f"| {p['model']} | +{p['ppl_tolerance']:.0%} | {p['graph_bytes'] / 2**20:.4f} | "
                     f"{compact} | {fixed} | {ratios} |")
    lines += ['', 'A byte ratio above one favors the specified compact CC format. This does '
              'not establish latency or energy. Only under a separate assumption of reading '
              'all these parameters once, without cache reuse, at equal sustained bandwidth '
              'does the ratio describe the parameter-stream component of time.', '',
              'Compute-limited equal-area screening and parameter-stream size answer different '
              'questions. At minimum, a complete latency model must respect compute, parameter '
              'and activation supply limits and scheduling dependencies. Selector delivery, '
              'input gathering, partial-sum traffic, buffering and the actual memory design '
              'remain unimplemented. Do not multiply the separate ideal gains and call the '
              'product a measured acceleration.', '',
              '[Per-seed accounting and source hashes](./results/linear_storage_summary.json) | '
              '[Conditional compute/area bounds](./PAYOFF_REPORT.md) | '
              '[Input-demand audit](./INPUT_DELIVERY_REPORT.md)']
    result = {'complete': True, 'cpu_only': True, 'new_model_evaluations': 0,
              'implemented_encoder': False, 'measured_traffic': False,
              'format_alpha': 2, 'value_bits': 16, 'points': points,
              'comparisons': comparisons, 'source_sha256': sources}
    (R / 'linear_storage_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    (ROOT / 'validation/LINEAR_STORAGE_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Verified shape-derived linear-weight encoding screen; no traffic or latency measurement.')


if __name__ == '__main__':
    main()
