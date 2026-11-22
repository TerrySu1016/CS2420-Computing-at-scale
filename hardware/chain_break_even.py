"""Conditional area-time sensitivity; never infer a full-array measurement from components."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTIER = ROOT/'validation/results/gcp_frontier_20261121h/summary.json'
HARDWARE = ROOT/'validation/results/chain_frontend_20261121/summary.json'
OUT = ROOT/'validation/results/chain_frontend_20261121'


def area_time_ratio(tile_ratio, frontend_increment, frontend_share, linear_time_share, slowdown):
    """Explicit hypothetical shares; unchanged work dilutes the tile saving."""
    if not (0 <= frontend_share <= 1 and 0 <= linear_time_share <= 1 and slowdown >= 1):
        raise ValueError('Invalid sensitivity assumptions')
    time_ratio = 1-linear_time_share*(1-tile_ratio)
    return (1+frontend_increment*frontend_share)*time_ratio*slowdown


def main():
    frontier, hardware = (json.loads(path.read_text()) for path in (FRONTIER, HARDWARE))
    physical = {r['mode']: r for r in hardware['records'] if r['rows'] == 128}
    if set(physical) != {0, 1, 2} or any(r['status'] != 'completed' for r in physical.values()):
        raise ValueError('All 128-row physical measurements are required')
    if any(r['status'] != 'passed' for r in hardware['final_netlist_checks']):
        raise ValueError('Physical output connectivity has not passed')
    direct = physical[0]['physical']['cell_area_um2']
    increments = {name: physical[mode]['physical']['cell_area_um2']/direct-1
                  for mode, name in ((1, 'lane_flags'), (2, 'deletion_index'))}
    rows = []
    for gate in frontier['quality_gates']:
        if not gate['cc_quality_passed']:
            continue
        ratio = gate['group_aligned_tile_ratio']
        for encoding, increment in increments.items():
            for linear_share in (1.0, .8, .5):
                for slowdown in (1.0, 1.02, 1.05):
                    time_ratio = area_time_ratio(ratio, increment, 0, linear_share, slowdown)
                    threshold = (1/time_ratio-1)/increment
                    rows.append(dict(model=gate['model'], quality_limit_percent=gate['limit_percent'],
                        cc_method=gate['cc_method'], structural_method=gate['structural_method'],
                        group_aligned_tile_ratio=ratio, encoding=encoding,
                        measured_frontend_area_increment=increment,
                        assumed_linear_time_share=linear_share, assumed_additional_slowdown=slowdown,
                        break_even_frontend_share=threshold,
                        conditional_area_time_ratio_at_frontend_share_10_percent=
                            area_time_ratio(ratio, increment, .1, linear_share, slowdown)))
    summary = dict(rows=rows, hardware_speedup_measured=False,
        scope='Post-hoc cross-scale component sensitivity, not a complete implementation',
        formula='(1 + q*f) * (1 - L*(1 - r)) * s',
        evidence_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (FRONTIER, HARDWARE)})
    (OUT/'break_even.json').write_text(json.dumps(summary, indent=2)+'\n')
    lines = ['# What would the measured frontend have to fit inside?', '',
        'This post-hoc sensitivity joins completed quality/work counts with the measured',
        '128-row frontend. It identifies requirements for a future integrated design;',
        'it is not measured chip area, throughput, energy or a demonstrated net benefit.', '',
        'Let r be the conservative 126-lane CC / observed-channel tile-count ratio.',
        'Let q be the measured fractional frontend cell-area increase (27.37% for the',
        'deletion index). Let f be the unknown fraction of the baseline chip occupied',
        'by precisely the replaceable direct frontend, with interfaces counted once.',
        'Let L be the unknown fraction of baseline time that scales with these linear',
        'tile counts, and s >= 1 the additional slowdown from routing/input service.',
        'Under these explicit separability assumptions the area-time ratio is', '',
        '`R = (1 + q*f) * (1 - L*(1 - r)) * s`.', '',
        'Thus a conditional area-time benefit requires', '',
        '`f < (1 / ((1 - L*(1 - r))*s) - 1) / q`.', '',
        'A nonpositive threshold means there is no benefit even with zero frontend',
        'share under those assumptions. This model assumes proportional replication',
        'of the measured frontend and unchanged remaining chip area; SRAM, wiring',
        'between groups, clock tree and layout interactions can invalidate it.', '',
        '## Illustrative requirements at the frozen +5% PPL limit', '',
        'These rows use RIA-style CC and deletion indexing. Wanda-style CC has the',
        'same static work at this limit; every eligible point and both encodings are',
        'retained in the machine-readable sensitivity. Shares are assumptions, not',
        'fitted values or measured properties of a complete accelerator.', '',
        '| Model | Assumed linear-time share L | Additional slowdown s | Required frontend share f below |',
        '|---|---:|---:|---:|']
    for row in rows:
        if (row['quality_limit_percent'] == 5 and row['cc_method'] == 'nm_ria_lsa_ls'
                and row['encoding'] == 'deletion_index' and row['assumed_additional_slowdown'] in (1, 1.02)):
            lines.append(f'| {row["model"]} | {row["assumed_linear_time_share"]:.0%} | '
                f'{row["assumed_additional_slowdown"]:.2f} | {100*row["break_even_frontend_share"]:.2f}% |')
    lines += ['', '## What remains to measure', '',
        'Obtain f from one integrated direct/CC array with shared interfaces, and L/s',
        'from an identical workload schedule including input-bank service, fill/drain,',
        'nonlinear work and vocabulary-head policy. A 42-group CC tile may demand 168',
        'distinct input words instead of 128 direct words. The current frontend does',
        'not implement that external supply network, so it cannot certify s.', '',
        'At the looser +10% quality limit the observed 7/8 channel control passes.',
        'Its packed static work matches CC, while conservative group alignment adds',
        'CC work. No positive frontend allowance exists there. At tighter limits the',
        'comparator can be a wider channel point or dense fallback; the full file',
        'preserves this threshold dependence and the sparse sampled-frontier limitation.', '',
        'This provides a falsifiable engineering target without declaring a novel',
        'encoding or replacing a missing full-system measurement with a component ratio.', '']
    (OUT/'BREAK_EVEN.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'conditional_scenarios': len(rows), 'frontend_increments': increments}))


if __name__ == '__main__':
    main()
