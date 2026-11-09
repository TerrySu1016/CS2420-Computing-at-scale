"""Join verified quality frontiers with explicitly conditional cost bounds."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ccpack.cost_bounds import routing_allowance

RESULTS = ROOT / 'validation/results'


def main():
    filenames = ['phase4_refined_summary.json', 'opt350_refined_summary.json',
                 'phase4_confirmation_summary.json', 'fp_broadcast_summary.json']
    evidence = {name: json.loads((RESULTS / name).read_text(encoding='utf8')) for name in filenames}
    assert all(x['complete'] for x in evidence.values())
    hardware = evidence['fp_broadcast_summary.json']
    alpha2 = next(r for r in hardware['records'] if r['alpha'] == 2)
    alpha1 = next(r for r in hardware['records'] if r['alpha'] == 1)
    area_ratio = alpha2['physical']['cell_area_um2'] / alpha1['physical']['cell_area_um2']
    hardware_gate = all(r['setup_met_at_10ns'] and not r['electrical_violation_lines'] for r in [alpha1, alpha2])
    points, scenarios, dense_scenarios = [], [], []
    lines = ['# Quality-matched hardware payoff: what the evidence permits', '',
             'This report joins the verified development frontiers, the fresh OPT-125M confirmation '
             'and the integrated 16-receiver hardware study. It reports conditional bounds; it does '
             'not report measured model latency, energy or a completed chip.', '',
             '## Keep two comparisons separate', '',
             '1. **Same provisioned chip.** Both models run on the same CC-capable array. '
             'Selector area and the available clock are shared costs; switching a layer to channel '
             'pruning does not recover silicon. Compare schedules and model quality.',
             '2. **Separately provisioned implementations.** Compare a direct-input design with a '
             'CC-capable design. Charge selector/broadcast area globally, including during layers '
             'that do not use CC. Equal PE count and equal chip area are different constraints.', '',
             'Let T_ref and T_CC be measured quality-matched block tile counts, U unchanged linear '
             'tile work, R additional CC stall/gather work in the same time units, q the global '
             'clock ratio, and a a provisioned area ratio. Under equal time per tile, valid input '
             'delivery and continuously divisible PE throughput:', '',
             '- Fixed PE count: S = q (T_ref + U) / (T_CC + U + R).',
             '- Equal PE-array area approximation: S_area = (q/a) (T_ref + U) / (T_CC + U + R).',
             '- To exceed target s, require R < (q/a)(T_ref + U)/s - T_CC - U '
             '(use a = 1 for fixed PE count). Equality gives break-even, not a speedup.', '',
             'The area formula excludes fixed chip area, discrete array dimensions, memory, '
             'nonlinear operators and resource sharing outside the measured macro. U below includes '
             'only the vocabulary head and OPT-350M embedding projections. Other common work can '
             'further reduce end-to-end gains.', '',
             'With different schedules, use S = q (T_ref + U + R_ref) / '
             '(T_CC + U + R_CC). The screen below assumes reference scheduling is '
             'included in the baseline. Equal tile counts do not imply equal runtime: '
             'method-specific input and partial-sum traffic may differ. A negative '
             'or zero allowance rules out positive net extra work only under the stated '
             'screen, not every possible dataflow or compiler implementation.', '',
             '## Development frontiers', '',
             'Each selected point must satisfy the PPL limit on both datasets for every one of '
             'the three development seeds. Only measured points are selected, with dense fallback. '
             'Both grids were adaptively refined; they are not continuous optima.', '',
             '| Model | PPL limit | Channel block tiles | CC block tiles | Unchanged linear tiles | '
             'Extra-work allowance, equal clock / PE count | Ideal linear-only speedup |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for model, filename, unchanged in [('OPT-125M', 'phase4_refined_summary.json', 2358),
                                       ('OPT-350M', 'opt350_refined_summary.json', 1636)]:
        frontiers = [x for x in evidence[filename]['matched_quality_frontiers'] if x['criterion'] == 'both']
        assert len(frontiers) == 2
        for frontier in frontiers:
            tolerance = frontier['ppl_tolerance']
            ref = frontier['selected']['graph_sensitive']['tiles']
            cc = frontier['selected']['cc_sensitive']['tiles']
            allowance = routing_allowance(ref, cc, unchanged)
            ideal = (ref + unchanged) / (cc + unchanged)
            dense_tiles = 5184 if model == 'OPT-125M' else 18432
            requires_cc = cc < dense_tiles
            selected_area_ratio = area_ratio if requires_cc else 1.
            point = {'model': model, 'ppl_tolerance': tolerance, 'reference_tiles': ref,
                     'cc_tiles': cc, 'unchanged_linear_tiles': unchanged,
                     'cc_choice_requires_packing': requires_cc,
                     'equal_clock_fixed_pe_extra_work_allowance': allowance,
                     'ideal_linear_only_speedup': ideal}
            points.append(point)
            dense_scenarios.append({
                'model': model, 'ppl_tolerance': tolerance, 'dense_tiles': dense_tiles,
                'unchanged_linear_tiles': unchanged,
                'channel_tiles': ref, 'cc_tiles': cc,
                'channel_fixed_pe_no_stall_speedup': (dense_tiles + unchanged) / (ref + unchanged),
                'cc_fixed_pe_no_stall_speedup': (dense_tiles + unchanged) / (cc + unchanged),
                'cc_macro_equal_area_no_stall_speedup': (dense_tiles + unchanged) / (selected_area_ratio * (cc + unchanged)),
                'cc_fixed_pe_extra_work_allowance': routing_allowance(dense_tiles, cc, unchanged),
                'cc_macro_equal_area_extra_work_allowance': routing_allowance(dense_tiles, cc, unchanged, 1 / selected_area_ratio),
                'selected_area_ratio': selected_area_ratio,
                'conditional_only': True,
            })
            lines.append(f'| {model} | +{tolerance:.0%} | {ref} | {cc} | {unchanged} | '
                         f'{allowance:.1f} | {ideal:.5f}x |')
            for q in [1., .99, .98, .95]:
                for area, kind in [(1., 'fixed_PE_count'), (selected_area_ratio, 'macro_ratio_screening_only')]:
                    scenarios.append({**point, 'clock_ratio': q, 'area_ratio': area,
                                      'comparison': kind, 'target_speedup': 1.,
                                      'extra_work_allowance': routing_allowance(ref, cc, unchanged, q / area),
                                      'no_extra_work_speedup': q / area * ideal})
    lines += ['', '## Against the uncompressed reference', '',
              'Compression can save work relative to dense while still losing to a stronger '
              'compressed baseline. This table uses the same selected quality limits and '
              'includes unchanged linear work. It assumes a common clock and zero extra '
              'stalls. The last column additionally extrapolates the macro area ratio to a '
              'separate equal-area CC implementation. These are conditional linear-work '
              'ratios, not observed acceleration; dense itself has no pruning quality loss.', '',
              '| Model | Allowed PPL loss | Channel / dense ideal speedup | CC / dense ideal speedup | '
              'CC / dense equal-area screening |', '|---|---:|---:|---:|---:|']
    for p in dense_scenarios:
        lines.append(f"| {p['model']} | +{p['ppl_tolerance']:.0%} | "
                     f"{p['channel_fixed_pe_no_stall_speedup']:.5f}x | "
                     f"{p['cc_fixed_pe_no_stall_speedup']:.5f}x | "
                     f"{p['cc_macro_equal_area_no_stall_speedup']:.5f}x |")
    confirmation = evidence['phase4_confirmation_summary.json']
    lines += ['', '## Fresh OPT-125M check', '',
              f"Both fresh seed point gates passed, by method: **{confirmation['method_point_gates']}**.", '',
              f"The predeclared comparison's confirmed extra-work allowance is "
              f"**{confirmation['equal_clock_extra_work_allowance']}** tile units. A null allowance means "
              'one or both frozen pipelines failed the required quality gate; it is not zero-cost '
              'evidence. Individual document intervals and gate crossings remain in the '
              '[confirmation report](./PHASE4_CONFIRMATION_REPORT.md). OPT-350M has no fresh '
              'confirmation in this campaign.', '',
              '## Hardware-informed screening, with explicit extrapolation', '',
              f'The measured 16-receiver alpha-2/direct-input cell-area ratio is **{area_ratio:.6f}**. '
              f'Both designs met this study\'s common 10 ns setup and electrical checks: **{hardware_gate}**. '
              'This uses the integrated macro only, without adding areas from the earlier separate '
              'designs. The original single-PE 5 ns failures are retained.', '',
              'The table below asks a conditional question: if the complete PE array had this '
              'macro area ratio, a common clock, perfect continuously divisible utilization, and '
              'the already measured model quality, how much extra CC work could it tolerate at '
              'equal PE-array area? These assumptions have not been established for a full chip.', '',
              '| Model | PPL limit | Conditional extra-work allowance at equal area | '
              'Conditional speedup if R = 0 |', '|---|---:|---:|---:|']
    for case in scenarios:
        if case['comparison'] == 'macro_ratio_screening_only' and case['clock_ratio'] == 1.:
            lines.append(f'| {case["model"]} | +{case["ppl_tolerance"]:.0%} | '
                         f'{case["extra_work_allowance"]:.2f} | {case["no_extra_work_speedup"]:.5f}x |')
    lines += ['', 'Zero or negative allowance rules out positive additional work under that stated '
              'scenario. A positive allowance identifies a region worth implementing; it is not '
              'evidence that an actual input schedule fits within it. Clock-ratio scenarios '
              '1.00/0.99/0.98/0.95 are preserved in the JSON as sensitivity analysis, not measured chip clocks.', '',
              'If the selected CC option is the dense fallback, it contains no packed groups: '
              'a separately provisioned implementation can use the direct-input design, so '
              'its area ratio is one. This whole-model fallback does not refund selector '
              'area in individual graph layers of a chip that still needs CC elsewhere.', '',
              '![Conditional area-adjusted development curves](./figures/phase4/payoff_screen.png)', '',
              'The figure applies the macro area ratio to the CC linear-work curve as an explicit '
              'screening assumption at equal clock and zero additional stalls. Its C4 intervals '
              'condition on the three development pipelines. The table above, rather than the '
              'mean curve crossing, applies the required all-seed, both-dataset quality gate.', '',
              '## Input-delivery requirement', '',
              'For a packed column group g, let u_g be the number of distinct original inputs '
              'selected by any receiver. Then 1 <= u_g <= alpha. Delivering one packed column per '
              'cycle requires u_g available input words for that column, or a prefetched schedule '
              'that supplies the same throughput. With p word reads per cycle and no overlap, '
              'delivery needs at least ceil(u_g/p) cycles. A buffer does not create sustained '
              'read bandwidth. Finite prefetch, cross-column reuse and banking require a specified '
              'schedule rather than assuming this bound is the achieved latency.', '',
              'The integrated test drives alpha FP16 words per cycle into a shared bank. It '
              'validates selection and arithmetic after those words arrive; it does not implement '
              'the gather addresses, bank conflicts, SRAM access energy or DRAM path. Channel '
              'pruning can also shrink activations between FFN layers, while CC generally keeps '
              'the original input dimensions. Equal weight work does not erase this difference.', '',
              'The mixed-candidate prototype currently minimizes tile work. It must not be '
              'presented as a validated routing-aware optimizer until actual candidate schedules '
              'supply the missing costs. The generic mixed-allocation idea is credited to prior work.', '',
              '[Refined OPT-125M evidence](./REFINED_CURVES_REPORT.md) | '
              '[OPT-350M evidence](./OPT350_REFINED_REPORT.md) | '
              '[Integrated hardware](./FP_BROADCAST_REPORT.md) | '
              '[Machine-readable bounds](./results/payoff_summary.json)']
    result = {'complete': True, 'measured_model_latency': False, 'full_chip_claim': False,
              'points': points, 'conditional_scenarios': scenarios,
              'dense_reference_scenarios': dense_scenarios,
              'macro_area_ratio_alpha2': area_ratio, 'macro_10ns_pair_passed': hardware_gate,
              'fresh_confirmation_method_gates': confirmation['method_point_gates'],
              'source_summary_sha256': {f: hashlib.sha256((RESULTS / f).read_bytes()).hexdigest() for f in filenames},
              'summary_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (RESULTS / 'payoff_summary.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    (ROOT / 'validation/PAYOFF_REPORT.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    plot_screen(evidence, area_ratio)
    print('Quality frontiers and conditional hardware bounds joined; no measured latency claim.')


def plot_screen(evidence, area_ratio):
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['pdf.fonttype'] = 42
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout='constrained', sharey=True)
    for ax, (model, filename, unchanged, dense) in zip(axes, [
            ('OPT-125M', 'phase4_refined_summary.json', 2358, 5184),
            ('OPT-350M', 'opt350_refined_summary.json', 1636, 18432)]):
        for method, label, color, area in [
                ('graph_sensitive', 'Channel + LS', '#484848', 1.),
                ('cc_sensitive', f'CC + LS, area × {area_ratio:.3f}', '#237B75', area_ratio)]:
            points = sorted([p for p in evidence[filename]['series'] if p['method'] == method], key=lambda p: p['tiles'])
            x = [area * (p['tiles'] + unchanged) / (dense + unchanged) for p in points]
            if model == 'OPT-125M':
                y = np.array([p['c4_ratio'] for p in points])
                ci = np.array([p['c4_ratio_conditional_95_ci'] for p in points])
            else:
                y = np.array([p['c4_to_dense']['ppl_ratio'] for p in points])
                ci = np.array([p['c4_to_dense']['paired_document_95_ci'] for p in points])
            ax.errorbar(x, y, yerr=[y - ci[:, 0], ci[:, 1] - y], fmt='-o',
                        color=color, label=label, capsize=2, markersize=4)
        ax.axhline(1.05, color='grey', ls=':')
        ax.axhline(1.1, color='grey', ls='--')
        ax.axvline(1., color='grey', lw=.8, alpha=.4)
        ax.plot([1.], [1.], marker='s', color='black', ms=4, label='Direct-input dense reference')
        ax.set(title=model, xlabel='Area-adjusted linear time proxy / dense reference')
        ax.grid(alpha=.15)
        ax.legend(fontsize=8)
    axes[0].set_ylabel('C4 PPL / dense PPL; conditional document intervals')
    fig.suptitle('Screening extrapolation: common clock, zero extra stalls, macro area ratio applied globally', fontsize=10)
    directory = ROOT / 'validation/figures/phase4'
    fig.savefig(directory / 'payoff_screen.png', dpi=180)
    fig.savefig(directory / 'payoff_screen.pdf')
    plt.close(fig)


if __name__ == '__main__':
    main()
