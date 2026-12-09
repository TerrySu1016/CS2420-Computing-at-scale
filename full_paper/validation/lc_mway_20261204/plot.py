"""Plot the completed group-size measurements without imputing missing runs."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--output', default='C:/CCResearch/lc_mway_20261204')
args = parser.parse_args(); out = Path(args.output)
data = json.loads((out/'summary.json').read_text())
rows = data['rows']
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'savefig.bbox': 'tight'})
models = sorted({r['model'] for r in rows})
for model in models:
    selected = [r for r in rows if r['model'] == model and r['seed'] == 0]
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.0))
    for rho, color in ((.75, '#176B87'), (.875, '#CA6A33')):
        rs = sorted([r for r in selected if r['rho'] == rho], key=lambda r: r['max_group'])
        if not rs:
            continue
        x = [r['max_group'] for r in rs]
        label = f'{100*rho:g}% block tiles retained'
        for ax, key, title in zip(axes[0], ('wt_delta_pct', 'c4_delta_pct'), ('WikiText-2 validation', 'C4 development holdout')):
            ys = [r[key] for r in rs]
            ax.plot(x, ys, 'o-', color=color, label=label)
            ax.set_title(title); ax.set_ylabel('PPL increase over dense (%)')
            ax.axhline(10, ls='--', lw=1, color='#777777')
            for xx, yy in zip(x, ys):
                ax.annotate(f'{yy:.1f}%', (xx, yy), xytext=(3, 6), textcoords='offset points', fontsize=8, color=color)
        base = next((r for r in rs if r['max_group'] == 2), None)
        if base:
            for ax, key, title in zip(axes[1], ('prefix_adds_per_token', 'direction_bits_minimum'),
                                      ('Full prefix-bank additions', 'Minimum direction-code storage')):
                v0 = base['hardware_counts']['compressed_operator_cost_counts'][key]
                ys = [r['hardware_counts']['compressed_operator_cost_counts'][key]/v0 for r in rs]
                ax.plot(x, ys, 'o-', color=color, label=label)
                ax.set_title(title); ax.set_ylabel('Ratio to two-column LC')
    for ax in axes.flat:
        ax.set_xticks([2, 4, 8]); ax.set_xlim(1.5, 8.5); ax.set_xlabel('Maximum original columns per group')
        ax.grid(alpha=.18)
    axes[0, 0].legend(fontsize=8)
    fig.suptitle(f'OPT-{model.upper()}: fixed-scale LC, calibration seed 0', weight='bold')
    fig.text(.5, .006, 'Cost panels are analytical counts, not synthesized area or measured array speedup.',
             ha='center', fontsize=8)
    fig.tight_layout(rect=(0, .03, 1, .96))
    fig.savefig(out/f'group_size_{model}.pdf')
    fig.savefig(out/f'group_size_{model}.png', dpi=200)
    plt.close(fig)
print('Plotted', models)
