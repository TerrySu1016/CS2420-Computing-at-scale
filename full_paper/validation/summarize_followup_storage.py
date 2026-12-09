"""Exploratory specified-format accounting; never changes the quality gate."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.hybrid import decode_choices
from validation.prepare_phase3 import digest
from validation.summarize_compaction_followup import finished
from validation.summarize_linear_storage import encoding, shape, FAMILIES


def compact_encoding(config, record):
    depth, h, f = config['num_hidden_layers'], config['hidden_size'], config['ffn_dim']
    if record['config']['model'] == 'opt125':
        counts, widths = decode_choices(record['allocation'])
    else:
        counts, widths = record['allocation'], [f] * depth
    compact = {r['block']: r for r in record.get('compact_layers', [])}
    embed = config['word_embed_proj_dim']
    common = config['vocab_size'] * embed + (2 * h * embed if embed != h else 0)
    result = dict(block_values=0, common_linear_values=common,
                  header_bits=97 * (depth * 6 + 1 + (2 if embed != h else 0)),
                  permutation_bits=0, group_length_bits=0,
                  compact_selector_bits=0, fixed_selector_bits=0)
    tiles = 0
    for i in range(depth):
        for family in FAMILIES:
            m, n = shape(config, family)
            original_n = n
            packed = counts[f'{i}.{family}'] < original_n
            width = compact[i]['width'] if i in compact else widths[i]
            if family == 'fc1':
                m = width
            elif family == 'fc2':
                n = width
            g = counts[f'{i}.{family}'] if packed else n
            assert g <= n <= 2 * g or not packed
            result['block_values'] += m * g
            tiles += math.ceil(m / 128) * math.ceil(g / 128)
            if packed:
                if family == 'fc2' and i in compact:
                    groups = compact[i]['groups']
                    assert len(groups) == g and sum(map(len, groups)) == n
                    assert all(1 <= len(group) <= 2 for group in groups)
                    assert sum(len(group) == 2 for group in groups) == n - g
                result['permutation_bits'] += n * math.ceil(math.log2(n))
                result['group_length_bits'] += g
                result['compact_selector_bits'] += m * (n - g)
                result['fixed_selector_bits'] += m * g
    assert tiles == record['hardware']['tiles']
    result['value_bits'] = 16 * (result['block_values'] + common)
    shared = sum(result[k] for k in ['value_bits', 'header_bits', 'permutation_bits', 'group_length_bits'])
    for label in ['compact', 'fixed']:
        result[label + '_bytes'] = (shared + result[label + '_selector_bits'] + 7) // 8
    return result


def main():
    source = ROOT / 'validation/results/compaction_followup_summary.json'
    summary = json.loads(source.read_text())
    assert summary['complete']
    followup = finished('compaction_followup')
    graphs = {'opt125': [r for name in ['phase4_curves', 'phase4_refined'] for r in finished(name)
                        if r['config']['recipe'] == 'graph_sensitive'],
              'opt350': [r for name in ['opt350_refined', 'followup350_mild', 'followup350_bracket']
                        for r in finished(name) if r['config']['recipe'] == 'graph_sensitive']}
    points = []
    for model, entries in summary['frontiers'].items():
        config = json.loads((ROOT / '.cache/proposalc' / ('opt-125m' if model == 'opt125' else 'opt-350m') / 'config.json').read_text())
        for entry in entries:
            method = entry['method']
            if method != 'graph' and not method.endswith('_compact'):
                continue
            encoded = []
            for seed in [0, 1, 2]:
                if entry['dense_fallback']:
                    result = encoding(config, 'graph_sensitive', None, entry['tiles'])
                elif method == 'graph':
                    row = next(r for r in graphs[model] if r['config']['rho'] == entry['rho'] and r['config']['seed'] == seed)
                    result = encoding(config, 'graph_sensitive', row, row['hardware']['tiles'])
                else:
                    row = next(r for r in followup if r['config'] == {
                        'model': model, 'mode': method.removesuffix('_compact'), 'rho': entry['rho'],
                        'seed': seed, 'variant': 'compact'})
                    result = compact_encoding(config, row)
                encoded.append({'seed': seed, **result})
            points.append({'model': model, 'threshold': entry['threshold'], 'method': method,
                           'rho': entry['rho'], 'encoding': encoded,
                           'compact_bytes_range': [min(r['compact_bytes'] for r in encoded), max(r['compact_bytes'] for r in encoded)],
                           'fixed_bytes_range': [min(r['fixed_bytes'] for r in encoded), max(r['fixed_bytes'] for r in encoded)]})
    result = {'complete': True, 'exploratory_accounting_added_after_initial_350_compaction_result': True,
              'implemented_encoder': False, 'measured_traffic': False, 'points': points,
              'source_summary_sha256': digest(source), 'script_sha256': digest(Path(__file__))}
    lines = ['# Follow-up specified-format storage screen', '',
             'This exploratory accounting was added after the first 350M compaction result. '
             'It does not change the primary quality/work criterion or select new configurations. '
             'It reuses the [fully stated FP16 format](./LINEAR_STORAGE_REPORT.md): packed values, '
             'input permutations, one group-length flag and compact/fixed row selectors, plus '
             'the tied vocabulary matrix and any embedding projections. Headers are equal-size for all methods.', '',
             'Compacted FC1 row counts may be nonmultiples of 128. Storage uses their exact sizes; '
             'tile work rounds up. Compacted group lengths and selector counts are checked from '
             'the actual remapped groups. Biases, normalization/position data, alignment and working '
             'memory remain excluded. This is not a checkpoint encoder, memory-traffic measurement or latency model.', '',
             '| Model | PPL gate | Method | Budget | Compact format MiB, min–max seeds | Fixed selectors MiB, min–max seeds |',
             '|---|---:|---|---:|---:|---:|']
    for p in points:
        a = '–'.join(f'{x / 2**20:.4f}' for x in p['compact_bytes_range'])
        b = '–'.join(f'{x / 2**20:.4f}' for x in p['fixed_bytes_range'])
        lines.append(f"| {p['model']} | +{p['threshold']-1:.0%} | {p['method']} | {p['rho']:.1%} | {a} | {b} |")
    lines += ['', 'Frontiers are exactly the all-seed, both-dataset choices in '
              '[the main follow-up report](./COMPACTION_FOLLOWUP_REPORT.md). A smaller value here '
              'does not by itself pass the area/throughput screen, and separate ideal savings must not '
              'be multiplied to invent speedup.', '', '[Machine-readable accounting](./results/followup_storage_summary.json)']
    (ROOT / 'validation/results/followup_storage_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    (ROOT / 'validation/FOLLOWUP_STORAGE_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print('Verified exploratory storage screen for', len(points), 'frontier choices.')


if __name__ == '__main__':
    main()
