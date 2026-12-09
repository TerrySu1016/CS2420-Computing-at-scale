"""Render the preserved four-endpoint figure data with nonoverlapping labels."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / 'validation/results/context_packing_vs_heads_figure.json').read_text())
assert len(data['rows']) == 4
directory = ROOT / 'validation/figures/context_packing_vs_heads'
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2))
dense = {'validation': 28.802829755098283, 'c4_development': 23.269588506504377}
for label, color, marker in [('CC', '#087e8b', 'o'), ('Heads + FFN', '#8c4b9f', 's')]:
    rows = sorted([r for r in data['rows'] if r['method'] == label], key=lambda r: r['updates'])
    for axis, metric in zip(axes, dense):
        x, y = [r['input_tokens'] / 2**20 for r in rows], [r['ppl'][metric] for r in rows]
        axis.plot(x, y, marker=marker, color=color, lw=2, markersize=6, label=label)
        for xx, yy in zip(x, y):
            above = label == 'Heads + FFN'
            if metric == 'validation' and xx == 4:
                above = not above
            axis.annotate(f'{yy:.2f}', (xx, yy), xytext=(0, 9 if above else -16),
                          textcoords='offset points', ha='center', color=color, fontsize=9)
for axis, metric, title in zip(axes, dense, ['WikiText-2 validation', 'C4 development: 64 documents']):
    axis.axhline(1.1 * dense[metric], color='#555555', ls='--', lw=1.2, label='Dense +10% limit')
    axis.set(title=title, xlabel='Recovery input tokens (Mi tokens)', ylabel='Perplexity',
             xticks=[1, 4], xlim=(.65, 4.35))
    axis.grid(axis='y', alpha=.18)
axes[0].set_ylim(31.25, 32.68)
axes[1].set_ylim(24.78, 26.10)
fig.legend(*axes[0].get_legend_handles_labels(), loc='lower center', bbox_to_anchor=(.5, .09),
           ncol=3, frameon=False)
fig.suptitle('Matched 2048-token recovery: dataset rankings exchange at 4 Mi tokens', y=.99, fontsize=12)
fig.text(.5, .025, 'One development construction per method; point estimates, not independent confirmation.\n'
         'Detail near the quality limits. Other structural controls are reported separately.',
         ha='center', fontsize=8, color='#444444')
fig.tight_layout(rect=[0, .19, 1, .94])
for extension in ['png', 'svg']:
    fig.savefig(directory / f'comparison.{extension}', dpi=180)
plt.close(fig)
