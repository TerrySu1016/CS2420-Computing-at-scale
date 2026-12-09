"""Plot completed physical areas without implying whole-chip acceleration."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.hardware_catalog_runtime import verify_catalog


def main():
    path = ROOT / 'validation/results/certified_hardware_catalog.json'
    data = json.loads(path.read_text())
    checks = verify_catalog(ROOT, data)
    assert len(checks) == 10 and all(r['eligible'] for r in checks)
    lookup = {(r['family'], r['cluster'], r['alpha']): r for r in data['designs']}
    cases = [('one_hop', 1), ('broadcast', 4), ('broadcast', 8), ('predecode', 4), ('predecode', 8)]
    labels = ['One-row\npropagation', 'Broadcast\nK=4', 'Broadcast\nK=8', 'Predecode\nK=4', 'Predecode\nK=8']
    values = {alpha: [lookup[f, k, alpha]['final_area_um2'] / 1000 for f, k in cases] for alpha in [1, 2]}
    fig, ax = plt.subplots(figsize=(9.3, 4.7))
    for index in range(len(cases)):
        ax.plot([index, index], [values[1][index], values[2][index]], color='#b6bdc5', lw=2, zorder=1)
    for alpha, color, marker, label in [(1, '#2374a6', 'o', 'Direct: one candidate'), (2, '#d36a24', 'D', 'CC: two candidates')]:
        ax.scatter(range(len(cases)), values[alpha], s=55, marker=marker, color=color, label=label, zorder=3)
        for index, value in enumerate(values[alpha]):
            ax.annotate(f'{value:.3f}', (index, value), xytext=(0, -15 if alpha == 1 else 8),
                        textcoords='offset points', ha='center', fontsize=9, color=color)
    ax.set_xticks(range(len(cases)), labels)
    ax.set_ylabel('Final cell area (thousand um²)')
    ax.set_ylim(146.5, 169)
    ax.set_xlim(-.5, 4.5)
    ax.grid(axis='y', alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)
    ax.legend(loc='upper right', frameon=False, ncol=2)
    ax.set_title('Both platforms receive the same implementation options', loc='left', fontsize=13, pad=14)
    fig.text(.085, .02, '8×4 connected macros · same die, 10 ns target and Nangate45 typical corner\n'
             'All ten pass timing/electrical and final-connectivity checks. One physical run per design; no whole-chip measurement.', fontsize=8.7, color='#444444')
    fig.tight_layout(rect=(0, .105, 1, 1))
    directory = ROOT / 'validation/figures/certified_hardware'
    directory.mkdir(parents=True, exist_ok=True)
    for extension in ['png', 'svg']:
        fig.savefig(directory / ('areas.' + extension), dpi=180)
    plt.close(fig)
    provenance = {'source_sha256': {str(path.relative_to(ROOT)): digest(path),
                   str(Path(__file__).relative_to(ROOT)): digest(Path(__file__))},
                  'areas_thousand_um2': values, 'cases': cases, 'hardware_runtime_checks': checks,
                  'quality_evaluations': 0, 'whole_chip_acceleration_measured': False}
    (directory / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    print('CERTIFIED HARDWARE FIGURE COMPLETE', flush=True)


if __name__ == '__main__':
    main()
