"""Strict report for integrated arithmetic and shared-input broadcast."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'validation/results/fp_broadcast'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    records = []
    launch = json.loads((BASE / 'launch.json').read_text(encoding='utf8'))
    assert launch['rows'] == 16 and launch['target_period_ns'] == 10.
    for alpha in [1, 2, 4, 8]:
        out = BASE / f'a{alpha}'
        row = json.loads((out / 'record.json').read_text(encoding='utf8'))
        assert row['status'] == 'completed' and row['alpha'] == alpha and row['rows'] == 16
        assert row['source_sha256'] == launch['source_sha256']
        assert row['launch_sha256'] == sha(BASE / 'launch.json')
        assert row['cycles'] == 2112 and row['checked_outputs'] == 33792
        assert row['expected_flops'] == 16 * alpha + 16 * (80 + (alpha - 1).bit_length())
        assert row['shared_activation_bank_verified']
        assert row['vector_sha256'] == sha(out / 'vectors.txt')
        independence = json.loads((out / 'independence_record.json').read_text(encoding='utf8'))
        assert independence['status'] == 'completed' and independence['alpha'] == alpha
        assert independence['cycles'] == 16 * alpha + 512
        assert independence['mapped_netlist_sha256'] == sha(out / 'mapped.v')
        assert independence['vector_sha256'] == sha(out / 'independent_vectors.txt')
        for name in ['independent_rtl_sim.log', 'independent_gate_sim.log']:
            expected = f'PASS alpha={alpha} rows=16 cycles={independence["cycles"]} outputs={independence["checked_outputs"]}'
            assert expected in (out / name).read_text(encoding='utf8')
        row['independent_selector_validation'] = independence
        for filename in ['rtl_sim.log', 'gate_sim.log']:
            assert f'PASS alpha={alpha} rows=16 cycles=2112 outputs=33792' in (out / filename).read_text(encoding='utf8')
        for name, digest in row['source_sha256'].items():
            assert sha(ROOT / 'validation/source_snapshots' / (digest + Path(name).suffix)) == digest
        physical = row['physical']
        assert physical['clock_period_ns'] == 10.
        row['setup_met_at_10ns'] = float(physical['worst_slack_ns']) >= 0
        row['register_period_requirement_ns'] = 10 - float(physical['register_slack_ns'])
        row['electrical_violation_lines'] = [line for line in (out / 'openroad.log').read_text(encoding='utf8').splitlines()
                                             if '(VIOLATED)' in line and 'slack' not in line]
        row['raw_sha256'] = {name: sha(out / name) for name in ['record.json', 'mapped.v', 'physical.v',
                             'physical_metrics.json', 'rtl_sim.log', 'gate_sim.log', 'openroad.log', 'constraints.sdc']}
        records.append(row)
    assert len({(r['physical']['die_width_um'], r['physical']['die_height_um']) for r in records}) == 1
    for row in records:
        row['integrated_macro_area_change'] = row['physical']['cell_area_um2'] / records[0]['physical']['cell_area_um2'] - 1
    summary = {'complete': True, 'configurations': 4, 'records': records,
               'all_functional_checks_passed': True,
               'all_10ns_targets_passed': all(r['setup_met_at_10ns'] for r in records),
               'all_electrical_checks_passed': all(not r['electrical_violation_lines'] for r in records),
               'summary_source_sha256': sha(__file__),
               'scope': 'Sixteen streaming FP16/FP32 receivers with a shared registered activation bank. '
                        'Tall macro, free internal placement, Nangate45, ideal clock, global-route RC. '
                        'No inter-column partial-sum schedule, SRAM, CTS, detailed route/DRC, power or silicon.'}
    (ROOT / 'validation/results/fp_broadcast_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    width, height = records[0]['physical']['die_width_um'], records[0]['physical']['die_height_um']
    lines = ['# Integrated floating-point broadcast macro', '', summary['scope'], '',
             '**This separate implementation study uses a common 10 ns constraint.** The earlier four '
             '[single-PE 5 ns failures](./FP_MAC_REPORT.md) remain unchanged. A passing result here is '
             'not evidence that the old 5 ns target was achieved.', '',
             f'All four designs use the same {width} by {height} micrometer floorplan. '
             'Each RTL and mapped-netlist simulation checked 2,112 consecutive input cycles, '
             '33,792 receiver outputs, pipeline alignment and reset. Identical activation registers '
             'were merged and the expected flop count was verified.', '',
             'A separate selector-port test breaks the regular selector pattern in the original '
             'integration vectors: directed single-receiver changes and 512 independent random '
             'selector cycles use distinct finite lanes and multiply-by-one. Both compiled RTL '
             'and mapped simulators pass. This additional validation retains the original test '
             'vectors and measurement hashes.', '',
             '| Alpha | Post-repair cell area (um^2) | Extra area vs own alpha-1 baseline | '
             'Register period requirement (ns) | Worst slack at 10 ns | Setup met? | Electrical violations |',
             '|---:|---:|---:|---:|---:|---|---:|']
    for row in records:
        lines.append(f"| {row['alpha']} | {row['physical']['cell_area_um2']:.2f} | "
                     f"{row['integrated_macro_area_change']:.3%} | {row['register_period_requirement_ns']:.4f} | "
                     f"{float(row['physical']['worst_slack_ns']):.4f} | {row['setup_met_at_10ns']} | "
                     f"{len(row['electrical_violation_lines'])} |")
    lines += ['', '![Integrated macro comparison](./figures/phase4/fp_broadcast.png)', '',
              'The activation bank is physically shared, while selectors, weights and partial sums are '
              'independent per receiver. Arithmetic and distribution are measured in one design, so '
              'no areas from the previous separate studies are added. The ratio is specific to this '
              '16-receiver macro and to synthesis sharing, including common logic; it is not a full-chip ratio.', '',
              'The macro receives alpha FP16 words per cycle, plus per-receiver weights, selectors and '
              'partial sums. That interface is an explicit bandwidth requirement, not a demonstrated '
              'SRAM/controller schedule. Grouping metadata, activation address gathering, inter-column '
              'movement, integer array replication and unused operators still affect end-to-end cost.', '',
              'Cells are free to move within a tall rectangular floorplan. No per-PE fences force the '
              'layout of a specific systolic column. The register requirement is inferred from setup '
              'slack with 50 ps uncertainty; it is not separately closed maximum-frequency timing. '
              'One placement is measured per design; the small nonmonotonic timing differences are '
              'not evidence of a repeatable frequency benefit from adding selectors. '
              'No clock tree, detailed routing, power, silicon or measured language-model speedup is reported.', '',
              '[Declared protocol](../hardware/FP_BROADCAST_PROTOCOL.md) | '
              '[Machine-readable evidence](./results/fp_broadcast_summary.json) | '
              '[Original frontend study](./HARDWARE_FRONTEND_REPORT.md)']
    (ROOT / 'validation/FP_BROADCAST_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    plt.rcParams['pdf.fonttype'] = 42
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout='constrained')
    labels = [str(r['alpha']) for r in records]
    ratios = [100 * r['integrated_macro_area_change'] for r in records]
    axes[0].bar(labels, ratios, color=['#707070', '#24549d', '#477bbe', '#719dcc'])
    axes[0].set(title='16 receivers with shared inputs', xlabel='Maximum input group size alpha',
                ylabel='Area increase vs own direct-input baseline (%)')
    axes[0].axhline(0, color='grey', lw=.7)
    for i, value in enumerate(ratios):
        axes[0].annotate(f'{value:.2f}%', (i, value), ha='center', xytext=(0, 5), textcoords='offset points')
    axes[0].set_ylim(top=max(1., max(ratios) * 1.2))
    axes[1].plot(labels, [r['register_period_requirement_ns'] for r in records], 'o-', color='#24549d')
    axes[1].axhline(10., color='#af3939', ls='--', label='Common 10 ns constraint')
    axes[1].set(title='Ideal clock; global-route RC', xlabel='Maximum input group size alpha',
                ylabel='Register-path requirement (ns)')
    axes[1].legend(frameon=False, fontsize=9)
    for ax in axes:
        ax.spines[['top', 'right']].set_visible(False)
    out = ROOT / 'validation/figures/phase4'
    fig.savefig(out / 'fp_broadcast.png', dpi=180)
    fig.savefig(out / 'fp_broadcast.pdf')
    plt.close(fig)
    print(json.dumps({'all_10ns_targets_passed': summary['all_10ns_targets_passed'],
                      'area_changes': ratios, 'electrical_pass': summary['all_electrical_checks_passed']}))


if __name__ == '__main__':
    main()
