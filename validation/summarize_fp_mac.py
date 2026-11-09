"""Report the arithmetic-anchor outcomes, including the failed 5 ns target."""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'validation/results/fp_mac'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    rows = []
    for alpha in [1, 2, 4, 8]:
        out = BASE / f'a{alpha}'
        row = json.loads((out / 'record.json').read_text())
        assert row['status'] == 'completed' and row['vector_count'] == 13072
        for name in ['rtl_sim.log', 'gate_sim.log']:
            assert f'PASS alpha={alpha} vectors=13072' in (out / name).read_text()
        assert sha(out / 'vectors.txt') == row['vector_sha256']
        for name, digest in row['source_sha256'].items():
            archived = ROOT / 'validation/source_snapshots' / (digest + Path(name).suffix)
            assert sha(archived) == digest
        log = (out / 'openroad.log').read_text()
        # report_checks marks negative setup slack as VIOLATED too. Those are
        # timing failures, not electrical slew/cap/fanout violations.
        row['electrical_violation_lines'] = [line for line in log.splitlines()
                                             if '(VIOLATED)' in line and 'slack' not in line]
        row['setup_met_at_5ns'] = float(row['physical']['worst_slack_ns']) >= 0
        row['register_period_requirement_ns'] = 5 - float(row['physical']['register_slack_ns'])
        row['raw_sha256'] = {name: sha(out / name) for name in ['record.json', 'mapped.v', 'physical.v',
                             'physical_metrics.json', 'rtl_sim.log', 'gate_sim.log', 'openroad.log', 'constraints.sdc']}
        rows.append(row)
    for row in rows:
        row['single_pe_area_change'] = row['physical']['cell_area_um2'] / rows[0]['physical']['cell_area_um2'] - 1
    summary = {'complete': True, 'configurations': 4, 'records': rows,
               'all_functional_checks_passed': True,
               'all_5ns_targets_passed': all(r['setup_met_at_5ns'] for r in rows),
               'scope': 'Single registered streaming FP16 x FP16 + FP32 PE, not a full array. '
                        'HardFloat Release 1, Nangate45, ideal clock, global-route RC. '
                        'No CTS, detailed routing, SRAM, power, physical broadcast array or silicon measurement.'}
    (ROOT / 'validation/results/fp_mac_summary.json').write_text(json.dumps(summary, indent=2))
    lines = ['# Single floating-point PE: arithmetic anchor', '', summary['scope'], '',
             '**The 5 ns target failed for all four versions, including the direct-input baseline.** '
             'All four RTL and mapped-netlist simulations passed 13,072 exact-oracle vectors each. '
             'Functional success does not mean the design meets the intended clock.', '',
             '| Alpha | Mapped area (µm²) | Post-repair area (µm²) | Area increase vs alpha 1 | Register period requirement (ns) | 5 ns setup met? | Electrical violations |',
             '|---:|---:|---:|---:|---:|---|---:|']
    for row in rows:
        lines.append(f"| {row['alpha']} | {row['synthesis']['area']:.3f} | {row['physical']['cell_area_um2']:.3f} | "
                     f"{row['single_pe_area_change']:.2%} | {row['register_period_requirement_ns']:.4f} | "
                     f"{row['setup_met_at_5ns']} | {len(row['electrical_violation_lines'])} |")
    lines += ['', 'The period requirement is extracted from register-to-register setup slack at the declared '
              'constraint, including 50 ps uncertainty. It is not a separately closed timing result at a new '
              'clock. The arithmetic path requires a different pipeline or slower operating target; no constraint '
              'was relaxed to call these runs passing.', '',
              '![Single-PE area and timing](./figures/phase4/fp_mac.png)', '',
              'The selector overhead is modest relative to this particular arithmetic implementation at alpha 2, '
              'and rises with fan-in. The unchanged five-nanosecond failure demonstrates why a selector-only '
              'timing result cannot establish array frequency. A redesigned arithmetic pipeline can change these ratios.', '',
              'This design includes registered activation inputs, selector, weight, FP32 partial sum and result. '
              'It does not use the same register boundary as the isolated 128-receiver frontend. Do not add the two '
              'complete areas: shared registers/control and physical context would be double-counted. '
              'Only a combined array design can establish a calibrated whole-array percentage.', '',
              'The oracle uses integer significands and exact exponent alignment, with one nearest-even rounding '
              'to FP32. Edge cases cover subnormal operands, signed zeros, cancellation, infinities and canonical '
              'NaNs. Exception flags are omitted and not checked; the test is not exhaustive IEEE certification.', '',
              '[Protocol](../hardware/FP_MAC_PROTOCOL.md) · [Machine-readable evidence](./results/fp_mac_summary.json) · '
              '[Separate frontend report](./HARDWARE_FRONTEND_REPORT.md)', '',
              'Arithmetic IP: [Berkeley HardFloat Release 1](https://www.jhauser.us/arithmetic/HardFloat.html), '
              'John R. Hauser, copyright 2019 The Regents of the University of California. '
              'The unmodified archive and its BSD license are preserved in the pinned local dependency.']
    (ROOT / 'validation/FP_MAC_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), constrained_layout=True)
    labels = [str(r['alpha']) for r in rows]
    areas = [r['physical']['cell_area_um2'] for r in rows]
    times = [r['register_period_requirement_ns'] for r in rows]
    axes[0].bar(labels, areas, color=['#707070', '#24549d', '#477bbe', '#719dcc'])
    axes[0].set(xlabel='Maximum input group size α', ylabel='Post-repair cell area (µm²)', title='One FP16/FP32 streaming PE')
    for i, value in enumerate(areas):
        axes[0].text(i, value + 55, f'{value:,.0f}', ha='center', fontsize=9)
    axes[0].set_ylim(0, max(areas) * 1.15)
    axes[1].plot(labels, times, 'o-', color='#24549d')
    axes[1].axhline(5, color='#af3939', ls='--', label='5 ns target (all failed)')
    axes[1].set(xlabel='Maximum input group size α', ylabel='Register-path requirement (ns)', title='Ideal clock; global-route RC', ylim=(4.6, 7.6))
    axes[1].legend(frameon=False, loc='lower right')
    for ax in axes:
        ax.spines[['top', 'right']].set_visible(False)
    directory = ROOT / 'validation/figures/phase4'
    for extension in ['png', 'pdf']:
        fig.savefig(directory / ('fp_mac.' + extension), dpi=180)
    plt.close(fig)
    print(json.dumps({'functional_pass': True, 'five_ns_target_pass': summary['all_5ns_targets_passed'],
                      'electrical_violations': [len(r['electrical_violation_lines']) for r in rows]}))


if __name__ == '__main__':
    main()
