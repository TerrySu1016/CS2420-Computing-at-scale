"""Visualize why both platforms must be allowed their best completed circuit."""
import hashlib
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'validation/results/broadcast_frontier_summary.json'
data = json.loads(source.read_text())
assert data['status'] == 'audited' and len(data['designs']) == 6
row = next(r for r in data['workloads'] if (r['kind'], r['length'], r['input_words_per_cycle']) == ('prefill', 128, 256))
directory = ROOT / 'validation/figures/broadcast_comparator_effect'
directory.mkdir(parents=True, exist_ok=True)
baseline = np.array(row['direct']['cost'])
fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.3), gridspec_kw={'width_ratios': [1.15, 1]})
for alpha, method, label, color, marker in [('1', 'graph_sensitive', 'Structural', '#8c4b9f', 's'),
                                         ('2', 'cc_sensitive', 'CC', '#087e8b', 'o')]:
    items = sorted([r for r in row['all_options'][alpha] if r['method'] == method], key=lambda r: r['cluster'])
    values = np.array([r['cost'] for r in items]) / baseline[None]
    axes[0].plot([1, 4, 8], values.mean(1), color=color, marker=marker, lw=2, label=label)
    for x, seeds in zip([1, 4, 8], values):
        axes[0].scatter([x] * 3, seeds, color=color, s=12, alpha=.5)
axes[0].set(title='Each platform benefits from broadcasting', xlabel='Rows per broadcast stage',
            ylabel='Cost / best structural cost', xticks=[1, 4, 8], ylim=(.98, 1.39))
axes[0].axhline(1, color='#666666', ls='--', lw=1)
axes[0].legend(frameon=False)
ratios = [np.array(row['matched_cluster_ratios'][str(k)]) for k in [1, 4, 8]]
ratios.append(np.array(row['paired_cost_ratios']))
for i, values in enumerate(ratios):
    gap = (values - 1) * 100
    color = '#087e8b' if max(gap) < 0 else '#a75343'
    axes[1].scatter([i] * 3, gap, color=color, s=30)
    axes[1].vlines(i, min(gap), max(gap), color=color, lw=2)
    axes[1].annotate(f'{max(gap):+.3f}%', (i, max(gap)), xytext=(0, 10),
                     textcoords='offset points', ha='center', color=color, fontsize=9)
axes[1].axhline(0, color='#666666', ls='--', lw=1)
axes[1].set(title='A fixed-stage comparison changes the sign', ylabel='CC cost above structural cost (%)',
            xticks=range(4), xticklabels=['Both 1', 'Both 4', 'Both 8', 'Each best'], ylim=(-.40, .67), xlim=(-.5, 3.5))
for axis in axes:
    axis.spines[['top', 'right']].set_visible(False)
    axis.grid(axis='y', alpha=.18)
fig.suptitle('Old OPT-350M quality frontier: six completed circuits, 128-token prefill, 256 input words/clock', fontsize=10.5, y=.98)
fig.text(.5, .025, 'Normalization is paired by seed. Dots/ranges describe three development seeds, not confidence intervals.\n'
         '8x4 macro area times 128x128 logical cycles; not measured chip latency or energy. Predecode is excluded.',
         ha='center', fontsize=8, color='#444444')
fig.tight_layout(rect=[0, .13, 1, .94])
for extension in ['png', 'svg']:
    fig.savefig(directory / f'comparison.{extension}', dpi=180)
plt.close(fig)
(directory / 'provenance.json').write_text(json.dumps({'source_record_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'plot_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'new_measurements': 0,
    'selected_workload': {k: row[k] for k in ['kind', 'length', 'input_words_per_cycle']}}, indent=2) + '\n')
