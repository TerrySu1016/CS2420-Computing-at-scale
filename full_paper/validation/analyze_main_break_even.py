"""Report deterministic break-even algebra without altering frozen decisions."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def quantities(cc_area, direct_area, cc_cycles, direct_cycles):
    assert cc_area > direct_area > 0
    assert cc_cycles > 0 and direct_cycles > 0
    cost_ratio = cc_area * cc_cycles / (direct_area * direct_cycles)
    return {
        'actual_cell_area_premium': cc_area / direct_area - 1,
        'strict_break_even_cell_area_premium': direct_cycles / cc_cycles - 1,
        'signed_common_serial_cycle_threshold':
            (direct_area * direct_cycles - cc_area * cc_cycles) / (cc_area - direct_area),
        'zero_extra_common_work_favorable': cost_ratio < 1,
        'packed_cell_area_reduction_to_equality': max(0., 1 - 1 / cost_ratio),
        'actual_cost_ratio': cost_ratio,
    }


def main():
    source = ROOT / 'validation/results/main_confirmation_analysis.json'
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    destination = ROOT / 'validation/results/main_break_even.json'
    reportpath = ROOT / 'validation/MAIN_BREAK_EVEN_REPORT.md'
    assert not destination.exists() and not reportpath.exists(), 'Preserve original break-even report'
    result, launch = [json.loads(p.read_text()) for p in [source, launchpath]]
    assert result['status'] == 'audited' and result['all_declared_evidence_completed'] is True
    assert result['main_launch_sha256'] == digest(launchpath)
    assert result['recipes_reselected_after_confirmation'] is False
    rows = []
    for pair in launch['primary_cost_pairs']:
        group = sorted([r for r in result['cost_comparisons'] if r['pair_id'] == pair['id']], key=lambda r: r['seed'])
        assert [r['seed'] for r in group] == [5, 6, 7]
        for record in group:
            assert record['status'] == 'completed'
            assert {r['id'] for r in record['workloads']} == {r['id'] for r in launch['hardware_cost_contract']['workloads']}
            for workload in record['workloads']:
                values = quantities(workload['candidate_area_um2'], workload['reference_area_um2'],
                                    workload['candidate_cycles'], workload['reference_cycles'])
                assert abs(values['actual_cost_ratio'] - workload['macro_area_times_logical_cycles_ratio']) < 1e-12
                rows.append({'pair_id': pair['id'], 'seed': record['seed'], 'workload': workload['id'], **values})
    lines = ['# Main cost break-even quantities', '',
        'Every number below is an algebraic transformation of the completed frozen main costs. It changes no method or quality gate. Areas are standard-cell instance sums, not optimized die footprints; the 8-by-4 physical / 128-by-128 logical comparison is a sensitivity.', '',
        'Allowed premium is a strict upper limit for lower cost; equality is break-even. A nonpositive common-cycle threshold means the current endpoint has no nonnegative allowance for identical extra serial work. The required area reduction is a hypothetical target at unchanged cycles and direct reference, not a measured new implementation.', '',
        '| Pair | Workload | Seed | Actual cell premium (%) | Break-even premium (%) | Signed common-cycle threshold | CC cell-area reduction to equality (%) |',
        '|---|---|---:|---:|---:|---:|---:|']
    for row in rows:
        lines.append(f"| {row['pair_id']} | {row['workload']} | {row['seed']} | "
            f"{100 * row['actual_cell_area_premium']:.4f} | {100 * row['strict_break_even_cell_area_premium']:.4f} | "
            f"{row['signed_common_serial_cycle_threshold']:.3f} | {100 * row['packed_cell_area_reduction_to_equality']:.4f} |")
    lines += ['', 'Quality and downstream compatibility remain separate: see the [complete confirmation report](MAIN_CONFIRMATION_REPORT.md). These thresholds do not cover asymmetric extra work, new memory area, overlap, energy or clock changes.', '',
              '[Derivation and scope](MAIN_BREAK_EVEN_PROTOCOL.md) | [Raw values](results/main_break_even.json)', '']
    reportpath.write_text('\n'.join(lines), encoding='utf8')
    output = {'status': 'completed', 'created_utc': datetime.now(timezone.utc).isoformat(),
              'source_records_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [source, launchpath]},
              'source_sha256': {str(Path(__file__).relative_to(ROOT)): digest(Path(__file__)),
                  'validation/MAIN_BREAK_EVEN_PROTOCOL.md': digest(ROOT / 'validation/MAIN_BREAK_EVEN_PROTOCOL.md')},
              'rows': rows, 'report_sha256': digest(reportpath), 'new_model_evaluations': 0,
              'frozen_claim_decisions_changed': False, 'new_physical_implementation_measured': False}
    destination.write_text(json.dumps(output, indent=2) + '\n')
    print('MAIN BREAK-EVEN REPORT COMPLETE', len(rows), flush=True)


if __name__ == '__main__':
    main()
