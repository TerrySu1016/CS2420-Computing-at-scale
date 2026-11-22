"""Read completed evidence; never evaluates, selects endpoints or changes gates."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from ccpack.nm_assignment import METHODS
from validation.cluster_scale.grouping_gate import promotion, paired_interval

LABELS = dict(zip(METHODS, ['Wanda assignment + LS (control)', 'RIA assignment + LS (control)',
                          'OBS assignment + LS (candidate)', 'OBS, 128-input bands + LS (candidate)']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', required=True)
    args = parser.parse_args()
    directory = Path(args.results)
    paths = [directory / f'full-{i}.json' for i in (0, 4)]
    records = [json.loads(path.read_text(encoding='utf-8')) for path in paths]
    gate = promotion(records)
    remote_gate = directory / 'promotion.json'
    if remote_gate.exists() and json.loads(remote_gate.read_text()) != gate:
        raise RuntimeError('Stored promotion gate does not reproduce')
    rows = []
    for record in records:
        for method in METHODS:
            row = {'model': record['model']['model_id'], 'method': method}
            for dataset in ('wikitext_validation', 'c4_development'):
                value = record['methods'][method]['compressed'][dataset]
                if not math.isclose(math.exp(sum(value['window_nll'])/len(value['window_nll'])), value['ppl'], rel_tol=1e-12):
                    raise RuntimeError('Window losses do not reproduce PPL')
                row[dataset] = dict(dense_ppl=record['dense'][dataset]['ppl'], ppl=value['ppl'],
                    relative_ppl_percent=100*record['methods'][method]['relative_ppl_increase'][dataset])
            rows.append(row)
    summary = {'evidence_sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        'rows': rows, 'promotion': gate, 'new_method_established': False,
        'hardware_speedup_measured': False, 'independent_confirmation': False}
    (directory / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), sharey=True)
    for ax, record in zip(axes, records):
        for offset, dataset, color, label in ((-.18, 'wikitext_validation', '#0072B2', 'WikiText validation'),
                                              (.18, 'c4_development', '#D55E00', 'C4 development')):
            means, lows, highs = [], [], []
            for method in METHODS:
                pair = paired_interval(record['methods'][method]['compressed'][dataset]['window_nll'],
                    record['dense'][dataset]['window_nll'], 8 if dataset.startswith('wiki') else 1)
                mean = 100*math.expm1(pair['mean_candidate_minus_control_nll'])
                lower, upper = [100*math.expm1(x) for x in pair['descriptive_paired_95_interval']]
                means.append(mean)
                lows.append(max(0, mean-lower))
                highs.append(max(0, upper-mean))
            ax.bar(np.arange(4)+offset, means, .34, color=color, label=label,
                   yerr=[lows, highs], capsize=3, error_kw={'linewidth':.8})
        ax.axhline(0, color='#555555', linewidth=.8)
        ax.set_title(record['model']['model_id'].split('/')[-1])
        ax.set_xticks(np.arange(4), ['Wanda\ncontrol', 'RIA\ncontrol', 'OBS', 'OBS\n128-band'])
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', alpha=.18)
        ax.set_axisbelow(True)
    axes[0].set_ylabel('PPL change from dense (%) — lower is better')
    axes[1].legend(loc='upper left', frameon=False, fontsize=9)
    fig.suptitle('One-shot 3:4 FFN-output compression: development screen', fontsize=13)
    fig.text(.5, .025, 'Seed 11; 128 × 2048 calibration tokens. Error bars: paired descriptive 95% intervals.\n'
             'Other weights stay dense. These are quality results, not measured hardware speedups.',
             ha='center', fontsize=9, color='#444444')
    fig.tight_layout(rect=[0, .10, 1, .93])
    fig.savefig(directory / 'quality.png', dpi=180)
    plt.close(fig)
    lines = ['# GCP A100 grouping screen: completed development evidence', '',
        'The campaign tests four new grouping endpoints on two model families. It does not repeat',
        'the four full-endpoint methods submitted to Harvard. Small runtime smokes are excluded.', '',
        f'Frozen promotion gate passed: **{gate["scale_up_allowed"]}**. Eligible candidates: '
        + (', '.join(gate['eligible']) or 'none') + '.', '',
        'No novel method, independent confirmation, equal-area win or GPU speedup is established.',
        'The original one-shot column-combining research question remains open; a failed score/grouping',
        'candidate does not establish that every packing method is a dead end.', '',
        '![Paired development quality results](./quality.png)', '',
        'Error bars are descriptive paired bootstrap intervals for change from dense,',
        'not corrected confirmatory claims. All methods and both datasets are shown.', '',
        '## Matched quality results', '',
        'All methods retain three weights per four-input group in every FFN output projection.',
        'They use one LS fit, zero gradient updates, the same dense calibration covariances,',
        'the same singleton-OBS support selection and identical evaluation tokens. A negative',
        'PPL change is a development-set improvement, not a proven generalization gain.', '',
        '| Model | Method | WikiText PPL | Change | C4 development PPL | Change |',
        '|---|---|---:|---:|---:|---:|']
    for record in records:
        name = record['model']['model_id'].split('/')[-1]
        lines.append(f'| {name} | Dense | {record["dense"]["wikitext_validation"]["ppl"]:.6f} | — | '
                     f'{record["dense"]["c4_development"]["ppl"]:.6f} | — |')
        for row in [r for r in rows if r['model'] == record['model']['model_id']]:
            wt, c4 = row['wikitext_validation'], row['c4_development']
            lines.append(f'| {name} | {LABELS[row["method"]]} | {wt["ppl"]:.6f} | '
                         f'{wt["relative_ppl_percent"]:+.3f}% | {c4["ppl"]:.6f} | {c4["relative_ppl_percent"]:+.3f}% |')
    lines += ['', '## Calibration diagnostic', '',
        'Geometric mean of per-layer calibration NMSE ratios to the Wanda assignment control.',
        'A ratio below one indicates better local reconstruction; it does not establish better PPL.', '',
        '| Model | Method | Calibration NMSE ratio |', '|---|---|---:|']
    for record in records:
        baseline = record['methods'][METHODS[0]]['layers']
        for method in METHODS[1:]:
            ratios = [a['calibration_nmse']/b['calibration_nmse']
                      for a, b in zip(record['methods'][method]['layers'], baseline)]
            ratio = math.exp(sum(math.log(x) for x in ratios)/len(ratios))
            lines.append(f'| {record["model"]["model_id"]} | {LABELS[method]} | {ratio:.6f} |')
    lines += ['', '## What this does and does not show', '',
        'The two candidates must beat **both** optimized controls by at least 0.002 nats/token,',
        'have an upper paired descriptive bootstrap difference below zero, and remain within',
        '+10% dense PPL on both datasets in both models. All comparisons, including failures,',
        'are retained in [the exact gate](./promotion.json) and [summary](./summary.json).', '',
        'The data are the existing development pools, not untouched confirmation. One calibration',
        'seed is insufficient for a paper main result. Raw PPL across OPT and Qwen is not a',
        'model-size trend: tokenizer, model family and training all differ.', '',
        'Original input-index spans are only locality proxies. A freely permuted FFN producer',
        'can change their physical meaning; no wirelength or hardware benefit follows directly.', '',
        '## Resource observations', '',
        '| Model | Full four-method batch (s) | Peak allocated GPU MiB | Static linear MAC saving, including head |',
        '|---|---:|---:|---:|']
    for record in records:
        lines.append(f'| {record["model"]["model_id"]} | {record["seconds"]:.1f} | '
                     f'{record["peak_allocated_MiB"]:.1f} | {100*record["linear_macs_reduction_including_head"]:.3f}% |')
    lines += ['', 'These times include preparation within each model process and dense/compressed',
        'reference evaluation. Static MAC reduction is not measured latency, energy or area.',
        'Setup, downloads, smokes, tests and backups also consume VM time.', '',
        '## Reproduction and remaining work', '',
        '- [Frozen protocol](../../cluster_scale/GCP_GROUPING_PROTOCOL.md).',
        '- [OPT record](./full-0.json), [Qwen record](./full-4.json), [campaign ledger](./campaign.json).',
        '- The private research bucket retains immutable source/data releases and all endpoint weights/masks.',
        '- Exact source file and token hashes are embedded in each model record.',
        '- Compare Harvard channel/pair/chain/contiguous endpoints when available under the matched protocol.',
        '- Before a paper main claim: strong cost-matched controls, physical cost evidence, multiple seeds,',
        '  within-family model-size comparisons, fresh confirmation and downstream tasks.', '']
    (directory / 'REPORT.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps({'gate_passed': gate['scale_up_allowed'], 'endpoints': len(rows), 'ppl_evaluations': 2*len(rows)}))


if __name__ == '__main__':
    main()
