"""Static producer/input accounting from already verified masks; no GPU work."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def main():
    audit_path = ROOT / 'validation/results/input_delivery_summary.json'
    graph_path = ROOT / 'validation/results/phase4_curves.jsonl'
    alpha_path = ROOT / 'validation/results/alpha_ablation.jsonl'
    audit = json.loads(audit_path.read_text(encoding='utf8'))
    graphs = [json.loads(s) for s in graph_path.read_text().splitlines()]
    alphas = [json.loads(s) for s in alpha_path.read_text().splitlines()]
    assert audit['complete'] and audit['alpha_ledger_sha256'] == digest(alpha_path)
    points = []
    for config in audit['configurations']:
        alpha, rho = config['alpha'], config['rho']
        fc2 = [x for x in config['layers'] if x['key'].endswith('.fc2')]
        assert {x['key'] for x in fc2} == {f'{i}.fc2' for i in range(12)}
        assert all(x['shape'] == [768, 3072] and
                   x['cpu_mask_exactly_matches_evaluated_mask'] for x in fc2)
        graph = next(x for x in graphs if x['status'] == 'completed' and
                     x['config']['recipe'] == 'graph_sensitive' and
                     x['config']['rho'] == rho and x['config']['seed'] == 0)
        packed = next(x for x in alphas if x['status'] == 'completed' and
                      x['config']['alpha'] == alpha and x['config']['rho'] == rho)
        assert graph['hardware']['tiles'] == packed['hardware']['tiles']
        widths = graph['allocation']
        assert len(widths) == 12 and all(w % 128 == 0 for w in widths)
        used = sum(x['full_matrix_used_input_dimensions'] for x in fc2)
        saved = sum(6 * (24 - math.ceil(x['full_matrix_used_input_dimensions'] / 128))
                    for x in fc2)
        points.append({
            'alpha': alpha, 'rho': rho, 'seed': 0,
            'measured_block_tiles': packed['hardware']['tiles'],
            'cc_produced_ffn_hidden_values_per_token_summed_over_layers': 12 * 3072,
            'cc_mask_selected_fc2_input_dimensions_summed_over_layers': used,
            'graph_produced_ffn_hidden_values_per_token_summed_over_layers': sum(widths),
            'cc_to_graph_produced_value_ratio': 12 * 3072 / sum(widths),
            'cc_selected_to_graph_hidden_dimension_ratio': used / sum(widths),
            'unimplemented_dead_producer_fc1_tile_saving': saved,
            'hypothetical_tiles_after_dead_producer_compaction': packed['hardware']['tiles'] - saved,
            'hypothetical_layout_executed': False,
        })
    result = {'complete': True, 'cpu_only': True, 'new_quality_evaluations': 0,
              'points': points,
              'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in
                                [audit_path, graph_path, alpha_path, Path(__file__)]}}
    lines = [
        '# FFN producer footprint and an unimplemented compaction opportunity', '',
        'This calculation uses the complete six-point alpha mask audit and the matched-work '
        'seed-0 graph controls. It does not modify a model, its executed tile counts or its '
        'quality frontier. Counts sum values across twelve FFNs for one token; they are '
        '**not peak memory, measured traffic or energy**.', '',
        '| Alpha | Budget | CC produced hidden values | CC input dimensions selected | '
        'Channel produced hidden values | CC / channel production |',
        '|---:|---:|---:|---:|---:|---:|',
    ]
    for p in points:
        lines.append(f"| {p['alpha']} | {p['rho']:.1%} | "
                     f"{p['cc_produced_ffn_hidden_values_per_token_summed_over_layers']} | "
                     f"{p['cc_mask_selected_fc2_input_dimensions_summed_over_layers']} | "
                     f"{p['graph_produced_ffn_hidden_values_per_token_summed_over_layers']} | "
                     f"{p['cc_to_graph_produced_value_ratio']:.4f} |")
    lines += ['', 'At 87.5%, the current CC pipeline produces 23.08% more intermediate FFN '
              'values than the graph pipeline at the same block work. For alpha 2, its '
              'FC2 masks select 34,544 input dimensions across layers versus the graph '
              'pipeline\'s 29,952 retained hidden dimensions. These aggregate counts do '
              'not establish memory latency; scheduling and reuse determine transfers.', '',
              '## Dead producers: an explicit limit of the executed implementation', '',
              'A hidden feature never selected by any row of FC2 has an all-zero FC2 '
              'column. Removing its matching FC1 row and bias, then reindexing the FC2 '
              'selector metadata, preserves the FFN function in exact arithmetic. '
              'This is ordinary dead-feature elimination, not a proposed novel method. '
              'The current CC implementation keeps the original FC1 dimensions.', '',
              'For each layer with u selected hidden dimensions, physical row compaction '
              'could change FC1 work from 24 × 6 tiles to ceil(u / 128) × 6 tiles. '
              'The following is an **unimplemented analytical opportunity**, not a '
              're-evaluated or confirmed quality/cost point. It does not change the '
              'published measured frontiers or establish bitwise CUDA equivalence.', '',
              '| Alpha | Budget | Executed block tiles | Potential FC1 tiles removed | '
              'Hypothetical block tiles |', '|---:|---:|---:|---:|---:|']
    for p in points:
        lines.append(f"| {p['alpha']} | {p['rho']:.1%} | {p['measured_block_tiles']} | "
                     f"{p['unimplemented_dead_producer_fc1_tile_saving']} | "
                     f"{p['hypothetical_tiles_after_dead_producer_compaction']} |")
    lines += ['', 'Any future compaction experiment must physically build the new graph, '
              'reindex groups and input layout, check finite-precision quality, and '
              'recompute the all-seed same-quality frontiers. It is not legitimate to '
              'subtract these seed-0 estimates from every budget or from fresh-confirmed '
              'costs. The existing null payoff result applies to the stated executed '
              'pipeline, not every possible column-combining compiler.', '',
              '[Verified source masks](./INPUT_DELIVERY_REPORT.md) | '
              '[Machine-readable accounting](./results/input_footprint_summary.json)']
    (ROOT / 'validation/results/input_footprint_summary.json').write_text(
        json.dumps(result, indent=2), encoding='utf8')
    (ROOT / 'validation/INPUT_FOOTPRINT_REPORT.md').write_text(
        '\n'.join(lines) + '\n', encoding='utf8')
    print('Six static footprint comparisons verified; no quality evaluation or latency claim.')


if __name__ == '__main__':
    main()
