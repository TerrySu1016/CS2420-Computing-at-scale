"""Publication-oriented plots from completed raw development windows only."""
import argparse
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    args = parser.parse_args()
    root = Path(args.directory)
    records = [json.loads(p.read_text()) for p in (root/'opt-pilot.json', root/'qwen-pilot.json')]
    if any(r['status'] != 'completed' for r in records):
        raise RuntimeError('Do not draw a completed-campaign figure from partial endpoints')
    out = root/'figures'
    out.mkdir(exist_ok=True)
    datasets = ('wikitext_validation', 'c4_development', 'ptb_validation')
    labels = ('WikiText', 'Fresh C4', 'PTB')
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42})
    methods = ('int8_rtn', 'axis_cc', 'partition_2of4', 'static_codes', 'fixed_forward',
               'fixed_reverse', 'learned_forward', 'learned_reverse')
    names = ('INT8 reference', 'Axis CC + LS', 'Optimized 2:4 + LS', 'Static directions',
             'Fixed forward', 'Fixed reverse', 'Learned forward', 'Learned reverse')
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, record in zip(axes, records):
        for j, (dataset, label) in enumerate(zip(datasets, labels)):
            dense = record['methods']['dense']['evaluation'][dataset]['ppl']
            values = [record['methods'][m]['evaluation'][dataset]['ppl']/dense for m in methods]
            ax.scatter(values, np.arange(len(methods))+(j-1)*.18, label=label, s=30)
        ax.axvline(1, color='black', linewidth=.7)
        ax.set_xscale('log')
        ax.set_xlabel('PPL / own dense PPL (log scale; lower is better)')
        ax.set_yticks(range(len(names)), names)
        ax.set_ylim(len(names)-.5, -.5)
        ax.grid(axis='x', alpha=.18)
        ax.set_title(record['model']['model_id'].split('/')[-1]+' · '+record['dtype'].split('.')[-1])
    axes[1].legend(loc='lower right', frameon=False)
    fig.suptitle('One-shot full-linear compression: all controls retained', fontsize=13)
    fig.tight_layout()
    for suffix in ('pdf', 'svg', 'png'):
        fig.savefig(out/f'quality_comparison.{suffix}', dpi=180, bbox_inches='tight')
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, record in zip(axes, records):
        for order, color, shift in (('forward', '#1565c0', -.1), ('reverse', '#d55e00', .1)):
            for j, dataset in enumerate(datasets):
                row = next(r for r in record['decision']['rows'] if r['candidate'] == 'learned_'+order
                           and r['dataset'] == dataset)
                mean = row['nll_gain']
                ci = [-v for v in reversed(row['paired_delta_nll_ci95'])]
                ax.errorbar(mean, j+shift, xerr=[[max(0, mean-ci[0])], [max(0, ci[1]-mean)]],
                            fmt='o', color=color, capsize=3, label=order if j == 0 else None)
        ax.axvline(0, color='black', linewidth=.8)
        ax.axvline(.03, color='gray', linestyle=':', linewidth=.8)
        ax.set_title(record['model']['model_id'].split('/')[-1])
        ax.set_yticks(range(3), labels)
        ax.set_ylim(2.5, -.5)
        ax.set_xlabel('NLL gain vs strongest same-format control (nats)')
        ax.grid(axis='x', alpha=.18)
    axes[1].legend(frameon=False)
    fig.suptitle('Algorithm contribution · descriptive paired-window 95% intervals', fontsize=12)
    fig.tight_layout()
    for suffix in ('pdf', 'svg', 'png'):
        fig.savefig(out/f'algorithm_contribution.{suffix}', dpi=180, bbox_inches='tight')
    plt.close(fig)
    print(out)


if __name__ == '__main__':
    main()
