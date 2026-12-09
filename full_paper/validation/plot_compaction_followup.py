"""Scientific quality/work plots; bars are seed ranges, not confidence intervals."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from validation.summarize_compaction_followup import finished


def main():
    summary = json.loads((ROOT / 'validation/results/compaction_followup_summary.json').read_text())
    assert summary['complete']
    new = finished('compaction_followup')
    dense = {'opt125': next(r for r in finished('phase3') if r['config']['recipe'] == 'dense'),
             'opt350': next(r for r in finished('opt350_phase4') if r['config']['recipe'] == 'dense')}
    graph = {
        'opt125': [r for name in ['phase4_curves', 'phase4_refined'] for r in finished(name)
                   if r['config']['recipe'] == 'graph_sensitive'],
        'opt350': [r for name in ['opt350_refined', 'followup350_mild', 'followup350_bracket']
                   for r in finished(name) if r['config']['recipe'] == 'graph_sensitive']}
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'pdf.fonttype': 42, 'ps.fonttype': 42})
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.0), sharex='col')
    colors = {'Graph + LS': '#555b63', 'CC + LS, compact': '#2b6cb0',
              'Hybrid + LS, compact': '#b34e22', 'CC + LS, parent': '#7b9eb9'}
    for col, model in enumerate(['opt125', 'opt350']):
        unchanged, full = (2358, 7542) if model == 'opt125' else (1636, 20068)
        series = [('Graph + LS', graph[model])]
        if model == 'opt350':
            series.append(('CC + LS, parent', [r for r in finished('opt350_refined')
                                              if r['config']['recipe'] == 'cc_sensitive']))
        for mode, label in [('cc', 'CC + LS, compact'), ('hybrid', 'Hybrid + LS, compact')]:
            selected = [r for r in new if r['config']['model'] == model and
                        r['config']['mode'] == mode and r['config']['variant'] == 'compact']
            if selected:
                series.append((label, selected))
        for label, rows in series:
            grouped = {}
            for r in rows:
                grouped.setdefault(r['config']['rho'], {})[r['config']['seed']] = r
            for ri, split in enumerate(['validation', 'c4_heldout']):
                points = []
                for rho, group in grouped.items():
                    assert set(group) == {0, 1, 2}
                    x = np.array([(r['hardware']['tiles'] + unchanged) / full for r in group.values()])
                    y = np.array([r[split]['ppl'] / dense[model][split]['ppl'] for r in group.values()])
                    points.append((x.mean(), y.mean(), x.min(), x.max(), y.min(), y.max()))
                p = np.array(sorted(points))
                ax = axes[ri, col]
                # Identical seed values can place a floating-point mean a few
                # ulps beyond its min/max. Preserve the recorded range and only
                # clamp this round-off in the rendering widths.
                xerr = np.vstack((p[:, 0] - p[:, 2], p[:, 3] - p[:, 0]))
                yerr = np.vstack((p[:, 1] - p[:, 4], p[:, 5] - p[:, 1]))
                assert xerr.min() >= -1e-12 and yerr.min() >= -1e-12
                ax.errorbar(p[:, 0], p[:, 1], xerr=np.maximum(xerr, 0),
                            yerr=np.maximum(yerr, 0),
                            color=colors[label], label=label, marker='o', markersize=4,
                            linewidth=1.7, elinewidth=.8, capsize=2,
                            linestyle='--' if label.endswith('parent') else '-')
        for ri, name in enumerate(['WT validation', 'C4 development']):
            ax = axes[ri, col]
            ax.axhline(1.1, color='#976633', linewidth=.8, linestyle=':')
            ax.axhline(1.05, color='#789078', linewidth=.8, linestyle=':')
            ax.grid(alpha=.17)
            ax.set_ylabel(name + ' PPL / dense')
            if ri == 0:
                ax.set_title('OPT-125M' if model == 'opt125' else 'OPT-350M')
            else:
                ax.set_xlabel('Linear tile work / dense (including head and projections)')
        axes[0, col].legend(fontsize=8.5, loc='upper right', frameon=False)
    fig.suptitle('Support-preserving compaction and mixed choices: quality versus dimensioned work', fontsize=13)
    fig.text(.5, .013, 'Means and ranges over calibration seeds 0/1/2. Adaptive development data. '
             'Work excludes selector area, input stalls and nonlinear operations; this is not measured speedup.',
             ha='center', fontsize=8.5)
    fig.tight_layout(rect=(0, .038, 1, .95))
    out = ROOT / 'validation/figures/followup'
    out.mkdir(parents=True, exist_ok=True)
    for suffix in ['png', 'pdf']:
        fig.savefig(out / ('compaction_quality_work.' + suffix), dpi=190, bbox_inches='tight')
    print('Saved follow-up scientific figure.')


if __name__ == '__main__':
    main()
