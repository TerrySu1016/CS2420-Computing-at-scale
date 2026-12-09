"""Plot every tested batch/head budget near the declared quality boundary."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from validation.main_cost_layout import build_layout, generation_work
from validation.prepare_phase3 import digest


def main():
    sources = {}
    def read(name, lines=False):
        path = ROOT / name
        sources[name] = digest(path)
        return list(map(json.loads, path.read_text().splitlines())) if lines else json.loads(path.read_text())
    frontier = read('validation/results/refined_development_frontier.json')
    service = read('validation/results/refined_service_sensitivities.json')
    assert frontier['status'] == 'audited' and service['status'] == 'completed'
    assert frontier['confirmation_opened'] is False and service['confirmation_opened'] is False
    rows, reference = [], {}
    for model, short in [('opt-125m', 'opt125'), ('opt-350m', 'opt350')]:
        small = model == 'opt-125m'
        config = read('.cache/proposalc/' + model + '/config.json')
        h, f, count, heads = [config[k] for k in ['hidden_size', 'ffn_dim', 'num_hidden_layers', 'num_attention_heads']]
        shapes = {f'{i}.{name}': shape for i in range(count) for name, shape in {
            'fc1': [f, h], 'fc2': [h, f], **{f'self_attn.{p}_proj': [h, h] for p in ['q', 'k', 'v', 'out']}}.items()}
        dense_layout = build_layout(config, shapes, {}, [heads] * count)
        direct_area = min(d['final_area_um2'] for d in frontier['designs'] if d['eligible'] and d['alpha'] == 1 and d['cluster'] == 8)
        dense_cost = generation_work(dense_layout, kind='prefill', length=128, bandwidth=256, cluster=8)['cycles'] * direct_area
        dense = next(r for r in read('validation/results/' + ('phase3.jsonl' if small else 'opt350_phase4.jsonl'), True)
                     if r['status'] == 'completed' and r['config']['recipe'] == 'dense')
        quality_reference = {'validation': dense['validation']['ppl'], 'c4_development': dense['c4_heldout']['ppl']}
        reference[model] = {'dense_cost': dense_cost, 'dense_ppl': quality_reference}
        def append(method, ratio, seed, point, cost):
            rows.append({'model': model, 'method': method, 'rho': ratio, 'seed': seed,
                'cost_ratio_to_dense': cost / dense_cost,
                **{key + '_ratio': point[key]['ppl'] / value for key, value in quality_reference.items()}})
        def packed_cost(family, seed):
            entry = next(r for r in service['service_records'] if r['model'] == model and r['family'] == family and r['seed'] == seed)
            work = next(r for r in entry['workloads'] if (r['kind'], r['length'], r['input_words_per_cycle'], r['cluster']) == ('prefill', 128, 256, 8))
            # The primary curve uses original service, not the secondary
            # lossless omission or free-selection oracle.
            return work['original_cycles'] * work['best_measured_packed_area_um2']
        original = read('validation/results/' + ('opt125_moderate_batch.jsonl' if small else 'opt350_batch_transfer.jsonl'), True)
        for r in original:
            assert r['status'] == 'completed'
            ratio, seed = r['config']['rho'], r['config']['seed']
            append('CC: batch OBS', ratio, seed, r, packed_cost('obs_parallel|' + str(ratio), seed))
        for seed in [0, 1, 2]:
            raw = read(f'validation/results/batch_lower_{model}_seed{seed}.json')
            assert raw['status'] == 'completed'
            for p in raw['points']:
                append('CC: batch OBS', p['rho'], seed, p, packed_cost('obs_parallel|' + str(p['rho']), seed))
            names = ([f'validation/results/opt125_head_grid_seed{seed}.json', f'validation/results/opt125_head_midpoints_seed{seed}.json'] if small else
                     [f'validation/results/opt350_head_ffn_seed{seed}.json', f'validation/results/opt350_head_boundary_seed{seed}.json'])
            for name in names:
                raw = read(name)
                assert raw['status'] == 'completed'
                for p in raw['points']:
                    layout = p.get('layout')
                    if layout is None:
                        hw = p['hardware']
                        layout = build_layout(config, hw['shapes'], {}, hw['heads_per_block'])
                    cost = generation_work(layout, kind='prefill', length=128, bandwidth=256, cluster=8)['cycles'] * direct_area
                    append('Heads + FFN', p['rho'], seed, p, cost)
    keys = [(r['model'], r['method'], r['rho'], r['seed']) for r in rows]
    assert len(set(keys)) == len(keys)
    fig, axes = plt.subplots(2, 2, figsize=(11.6, 8.0), sharex='col')
    for column, (model, short) in enumerate([('opt-125m', 'opt125'), ('opt-350m', 'opt350')]):
        primary = next(r for r in frontier['workloads'] if r['model'] == short and
                       (r['kind'], r['length'], r['input_words_per_cycle']) == ('prefill', 128, 256))
        selected = {'CC: batch OBS': float(primary['primary_cc']['family'].split('|')[1]),
                    'Heads + FFN': float(primary['direct']['family'].split('|')[1])}
        for line, (metric, title) in enumerate([('validation_ratio', 'WikiText-2 development'), ('c4_development_ratio', 'C4 development')]):
            ax = axes[line, column]
            for method, color, marker in [('CC: batch OBS', '#2374a6', 'o'), ('Heads + FFN', '#d36a24', 's')]:
                selected_rows = [r for r in rows if r['model'] == model and r['method'] == method]
                curve = []
                for ratio in sorted({r['rho'] for r in selected_rows}):
                    group = sorted([r for r in selected_rows if r['rho'] == ratio], key=lambda r: r['seed'])
                    assert [r['seed'] for r in group] == [0, 1, 2]
                    x = np.asarray([r['cost_ratio_to_dense'] for r in group])
                    y = np.asarray([r[metric] for r in group])
                    curve.append((float(x.mean()), float(np.exp(np.log(y).mean()))))
                    ax.scatter(x, y, color=color, marker=marker, s=18, alpha=.75, zorder=3)
                    if ratio == selected[method]:
                        ax.scatter([x.mean()], [np.exp(np.log(y).mean())], s=85, facecolors='none', edgecolors=color, lw=1.4, zorder=4)
                        ax.annotate(f'r={ratio:g}', curve[-1], xytext=(5, 7 if method.startswith('CC') else -13),
                                    textcoords='offset points', color=color, fontsize=8)
                curve = np.asarray(curve)
                ax.plot(curve[:, 0], curve[:, 1], color=color, lw=1.1, label=method, zorder=2)
            ax.scatter([1.], [1.], marker='*', color='#333333', s=65, label='Dense reference', zorder=5)
            ax.axhline(1.1, color='#8f2831', ls='--', lw=1.0)
            ax.set_title(model.upper() + ' / ' + title, loc='left', fontsize=11)
            ax.set_ylabel('PPL / matched dense PPL')
            ax.grid(alpha=.17)
            ax.spines[['top', 'right']].set_visible(False)
            if line == 0:
                ax.legend(frameon=False, fontsize=8)
            else:
                ax.set_xlabel('Standard-cell area × modeled cycles / dense')
    fig.text(.08, .013, 'Development only: all tested batch/head budgets and seeds 0/1/2, including failures. Dashed line: +10% PPL limit.\n'
             'Prefill 128, 256 FP16 input words/clock; 8×4 physical macro / 128×128 logical schedule. Lines join geometric-mean PPL points;\n'
             'individual markers show fixed pipelines, not confidence intervals. Circled budgets are selected from the complete development grid.', fontsize=8)
    fig.tight_layout(rect=(0, .095, 1, 1))
    directory = ROOT / 'validation/figures/development_boundary'
    directory.mkdir(parents=True, exist_ok=True)
    for extension in ['png', 'svg']:
        fig.savefig(directory / ('quality_cost.' + extension), dpi=180)
    plt.close(fig)
    (directory / 'provenance.json').write_text(json.dumps({'source_records_sha256': sources,
        'plot_source_sha256': digest(Path(__file__)), 'rows': rows, 'reference': reference,
        'new_quality_evaluations': 0, 'all_tested_batch_and_head_budget_points_rendered': True,
        'workload_selected_before_independent_confirmation': True}, indent=2) + '\n')
    print('DEVELOPMENT QUALITY/COST FIGURE COMPLETE', len(rows), flush=True)


if __name__ == '__main__':
    main()
