"""Decompose completed frozen cost ratios; do not recompute scientific gates."""
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def main():
    source = ROOT / 'validation/results/main_confirmation_analysis.json'
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    protocol = ROOT / 'validation/MAIN_COST_COMPONENTS_PROTOCOL.md'
    destination = ROOT / 'validation/results/main_cost_components.json'
    reportpath = ROOT / 'validation/MAIN_COST_COMPONENTS_REPORT.md'
    assert not destination.exists() and not reportpath.exists(), 'Preserve original derived report'
    result, launch = [json.loads(p.read_text()) for p in [source, launchpath]]
    assert result['status'] == 'audited' and result['all_declared_evidence_completed']
    assert result['main_launch_sha256'] == digest(launchpath)
    assert result['recipes_reselected_after_confirmation'] is False
    decisions = {d['cost_pair_id']: d for d in launch['claim_decisions']}
    plans = {p['name']: p for p in launch['endpoint_plans']}
    primary_workload = launch['hardware_cost_contract']['primary_workload_id']
    rows, summaries = [], []
    for pair in launch['primary_cost_pairs']:
        role = 'primary' if decisions[pair['id']]['primary_for_workloads'] else 'secondary'
        group = sorted([r for r in result['cost_comparisons'] if r['pair_id'] == pair['id']], key=lambda r: r['seed'])
        assert [r['seed'] for r in group] == [5, 6, 7]
        for record in group:
            assert record['status'] == 'completed'
            assert {r['id'] for r in record['workloads']} == {r['id'] for r in launch['hardware_cost_contract']['workloads']}
            for workload in record['workloads']:
                a = workload['candidate_area_um2'] / workload['reference_area_um2']
                c = workload['candidate_cycles'] / workload['reference_cycles']
                o = workload['perfect_service_oracle_cycles'] / workload['reference_cycles']
                actual = workload['macro_area_times_logical_cycles_ratio']
                assert all(math.isfinite(v) and v > 0 for v in [a, c, o, actual])
                assert math.isclose(a * c, actual, rel_tol=0., abs_tol=1e-12)
                assert math.isclose(c, workload['modeled_cycle_ratio_at_imposed_common_footprint'], rel_tol=0., abs_tol=1e-12)
                assert math.isclose(o, workload['perfect_service_oracle_cost_ratio'], rel_tol=0., abs_tol=1e-12)
                area, service, remainder = (a - 1) * c, c - o, o - 1
                assert math.isclose(area + service + remainder, actual - 1, rel_tol=0., abs_tol=1e-12)
                rows.append({'pair_id': pair['id'], 'role': role, 'seed': record['seed'],
                    'model': pair['model_folder'], 'workload': workload['id'],
                    'cell_area_ratio': a, 'cycle_only_ratio': c, 'oracle_ratio': o,
                    'actual_cost_ratio': actual, 'actual_excess': actual - 1,
                    'ordered_area_term': area, 'ordered_service_term': service,
                    'oracle_remainder': remainder})
        selected = [r for r in rows if r['pair_id'] == pair['id'] and r['workload'] == primary_workload]
        assert len(selected) == 3
        summary = {'pair_id': pair['id'], 'model': pair['model_folder'], 'role': role,
            'candidate_budget': plans[pair['candidate_names'][0]]['initializer']['budget_ratio'],
            'reference_budget': plans[pair['reference_names'][0]]['initializer']['budget_ratio'],
            'workload': primary_workload,
            'ranges': {key: [min(r[key] for r in selected), max(r[key] for r in selected)] for key in
                       ['actual_cost_ratio', 'cycle_only_ratio', 'oracle_ratio', 'ordered_area_term',
                        'ordered_service_term', 'oracle_remainder']}}
        summaries.append(summary)
    assert len(rows) == 144 and len(summaries) == 4
    lines = ['# Main cost: ordered sensitivity components', '',
        'This report transforms every frozen cost record without changing quality or task decisions. '
        'Primary and prespecified secondary comparator roles remain separate. Ranges below are '
        'the observed spread of seeds 5/6/7, not confidence intervals.', '',
        'The selected opportunity workload is `' + primary_workload + '`. Ratios below one favor CC. '
        'The primary cost multiplies measured standard-cell instance area by modeled logical cycles. '
        'Cycle-only imposes equal area; the free-selection oracle is synthetic.', '',
        '| Model | Comparator role | CC / direct budget | Actual cost ratio | Cycle-only ratio | Oracle ratio |',
        '|---|---|---|---:|---:|---:|']
    def span(values, scale=1):
        return f'{values[0] * scale:.5f}--{values[1] * scale:.5f}'
    for row in summaries:
        lines.append(f"| {row['model']} | {row['role']} | {row['candidate_budget']:g} / {row['reference_budget']:g} | " +
                     ' | '.join(span(row['ranges'][key]) for key in ['actual_cost_ratio', 'cycle_only_ratio', 'oracle_ratio']) + ' |')
    lines += ['', 'The identity `a*c - 1 = (a - 1)*c + (c - o) + (o - 1)` decomposes excess cost '
        'in a specified order. The following terms are percentage points of the direct cost.', '',
        '| Model | Comparator role | Ordered area term | Ordered service term | Oracle remainder |',
        '|---|---|---:|---:|---:|']
    for row in summaries:
        lines.append(f"| {row['model']} | {row['role']} | " +
                     ' | '.join(span(row['ranges'][key], 100) for key in
                                ['ordered_area_term', 'ordered_service_term', 'oracle_remainder']) + ' |')
    lines += ['', 'Ranges of different terms need not have extrema at the same seed; add terms only '
        'within a raw row. The terms are not independently measured components. The remainder '
        'contains all endpoint differences retained by the oracle, not only arithmetic. Neither '
        'the equal-area scenario nor the oracle certifies a new physical implementation. The '
        '8-by-4 physical circuit / 128-by-128 logical schedule remains a cross-scale sensitivity.', '',
        '[All 144 rows](results/main_cost_components.json) | [Frozen quality and task decisions](MAIN_CONFIRMATION_REPORT.md) | '
        '[Break-even targets](MAIN_BREAK_EVEN_REPORT.md) | [Reporting protocol](MAIN_COST_COMPONENTS_PROTOCOL.md)', '']
    reportpath.write_text('\n'.join(lines), encoding='utf8')
    output = {'status': 'completed', 'created_utc': datetime.now(timezone.utc).isoformat(),
        'source_records_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [source, launchpath]},
        'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), protocol]},
        'rows': rows, 'opportunity_workload_summaries': summaries,
        'report_sha256': digest(reportpath), 'new_model_evaluations': 0,
        'frozen_claim_decisions_changed': False, 'independent_component_measurements': False}
    destination.write_text(json.dumps(output, indent=2) + '\n', encoding='utf8')
    print('MAIN COST COMPONENTS COMPLETE', len(rows), flush=True)


if __name__ == '__main__':
    main()
