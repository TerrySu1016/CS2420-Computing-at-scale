"""Render the complete frozen analysis, with the same unfavorable cases visible."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from validation.prepare_phase3 import digest


def main():
    source = ROOT / 'validation/results/main_confirmation_analysis.json'
    data = json.loads(source.read_text())
    assert data['status'] == 'audited' and data['all_declared_evidence_completed'] is True
    mainpath = ROOT / 'validation/main_confirmation_launch.json'
    assert digest(mainpath) == data['main_launch_sha256']
    launch = json.loads(mainpath.read_text())
    plans = {p['name']: p for p in launch['endpoint_plans']}
    directory = ROOT / 'validation/figures/main_confirmation'
    directory.mkdir(parents=True, exist_ok=True)

    def label(contrast):
        plan = plans[contrast['candidate_names'][0]]
        method = {'cc_batch_obs': 'CC: batch OBS', 'cc_score_ls': 'CC: score + LS',
                  'ffn_quadratic': 'FFN: quadratic', 'ffn_grid': 'FFN: grid', 'heads_ffn': 'Heads + FFN'}[plan['method']]
        return f"{plan['model_folder'].upper()}\n{method}, r={plan['initializer']['budget_ratio']:g}"

    def dense_reference(contrast):
        return all(plans[n]['method'] == 'dense' for n in contrast['reference_names'])

    contrasts = data['inference']['contrasts']
    quality = [r for r in contrasts if r['declaration']['scale'] == 'nll' and dense_reference(r['declaration'])]
    assert quality and all(r['status'] == 'completed' for r in quality)
    fig, ax = plt.subplots(figsize=(max(7.2, 1.8 * len(quality)), 4.7))
    for index, result in enumerate(quality):
        inference = result['inference']
        estimate = inference['ppl_geometric_mean_ratio']
        lo, hi = inference['ppl_ratio_family_95_interval']
        color = '#2374a6' if 'cc_' in plans[result['declaration']['candidate_names'][0]]['method'] else '#d36a24'
        ax.plot([index, index], [lo, hi], color=color, lw=2)
        ax.plot(index, estimate, 'o', color=color)
        ax.scatter(index + np.array([-.12, 0, .12]), inference['per_pipeline_ppl_ratio'], marker='x', color=color, s=23)
    ax.axhline(1.1, color='#8f2831', ls='--', lw=1.2, label='Prespecified +10% PPL limit')
    ax.axhline(1., color='#777777', ls=':', lw=1, label='Dense reference')
    ax.set_xticks(range(len(quality)), [label(r['declaration']) for r in quality], fontsize=8.5)
    ax.set_ylabel('Reserved C4: PPL / matched dense PPL')
    ax.set_title('Independent calibration seeds 5/6/7', loc='left')
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis='y', alpha=.2)
    ax.spines[['top', 'right']].set_visible(False)
    fig.text(.09, .02, 'Circles: fixed-pipeline geometric mean; crosses: each pipeline. Intervals: paired document bootstrap,\n'
             '256 reserved documents, 50,000 draws, declared-family adjustment. No population-of-seeds inference.', fontsize=8)
    fig.tight_layout(rect=(0, .11, 1, 1))
    for extension in ['png', 'svg']:
        fig.savefig(directory / ('quality.' + extension), dpi=180)
    plt.close(fig)

    workload_ids = [w['id'] for w in launch['hardware_cost_contract']['workloads']]
    pairs = launch['primary_cost_pairs']
    fig, axes = plt.subplots(1, len(pairs), figsize=(max(8, 6.4 * len(pairs)), 5.6), squeeze=False)
    cost_values, oracle_values = {}, {}
    for ax, pair in zip(axes[0], pairs):
        records = sorted([r for r in data['cost_comparisons'] if r['pair_id'] == pair['id']], key=lambda r: r['seed'])
        assert [r['seed'] for r in records] == [5, 6, 7]
        values = np.asarray([[next(w['macro_area_times_logical_cycles_ratio'] for w in r['workloads'] if w['id'] == key)
                              for key in workload_ids] for r in records])
        cost_values[pair['id']] = values.tolist()
        oracle = np.asarray([[next(w['perfect_service_oracle_cost_ratio'] for w in r['workloads'] if w['id'] == key)
                              for key in workload_ids] for r in records])
        oracle_values[pair['id']] = oracle.tolist()
        for index, key in enumerate(workload_ids):
            ax.plot([values[:, index].min(), values[:, index].max()], [index - .11, index - .11], color='#2374a6', lw=2)
            ax.scatter(values[:, index], index - .11 + np.array([-.04, 0, .04]), s=18, color='#2374a6',
                       label='Measured cell area × modeled cycles' if index == 0 else None)
            ax.plot([oracle[:, index].min(), oracle[:, index].max()], [index + .12, index + .12], color='#777777', lw=1)
            ax.scatter(oracle[:, index], index + .12 + np.array([-.04, 0, .04]), s=20, marker='x', color='#777777',
                       label='Synthetic free-selection / direct-area case' if index == 0 else None)
        ax.axvline(1., color='#8f2831', ls='--', lw=1.2)
        labels = [f"{w['kind']} {w['length']}, B={w['input_words_per_cycle']}" for w in launch['hardware_cost_contract']['workloads']]
        ax.set_yticks(range(len(labels)), labels, fontsize=8)
        ax.invert_yaxis()
        ax.set_xlabel('CC / direct: standard-cell area × modeled cycles')
        reference = plans[pair['reference_names'][0]]
        ax.set_title(pair['model_folder'].upper() + f" vs {reference['method']} r={reference['initializer']['budget_ratio']:g}", loc='left', fontsize=11)
        ax.legend(frameon=False, fontsize=7, loc='best')
        ax.grid(axis='x', alpha=.2)
        ax.spines[['top', 'right']].set_visible(False)
    fig.text(.07, .018, 'All declared workloads and all three pipelines. Below 1 favors CC. 8×4 physical macro / 128×128 logical schedule.\n'
             'Gray is an optimistic synthetic sensitivity at the measured direct cell area, not achieved hardware. Quality is a separate gate.', fontsize=8)
    fig.tight_layout(rect=(0, .09, 1, 1))
    for extension in ['png', 'svg']:
        fig.savefig(directory / ('cost.' + extension), dpi=180)
    plt.close(fig)

    tasks = list(launch['task_primary_metrics'])
    fig, axes = plt.subplots(1, len(tasks), figsize=(max(10, 4.4 * len(tasks)), 5.3), squeeze=False)
    for ax, task in zip(axes[0], tasks):
        rows = [r for r in contrasts if r['declaration']['scale'] == 'accuracy'
                and r['declaration']['benchmark'] == task and dense_reference(r['declaration'])]
        assert rows and all(r['status'] == 'completed' for r in rows)
        for index, result in enumerate(rows):
            inference = result['inference']
            lo, hi = np.asarray(inference['bonferroni_family_95_percentile_interval']) * 100
            estimate = 100 * inference['estimate_candidate_minus_reference']
            ax.plot([index, index], [lo, hi], color='#2374a6', lw=2)
            ax.scatter(index, estimate, s=26, color='#2374a6')
            ax.scatter(index + np.array([-.1, 0, .1]), np.asarray(inference['per_pipeline_delta']) * 100,
                       marker='x', s=20, color='#2374a6')
        thresholds = {r['declaration']['threshold'] for r in rows}
        for threshold in thresholds:
            ax.axhline(100 * threshold, color='#8f2831', ls='--', lw=1.2)
        ax.axhline(0, color='#777777', ls=':', lw=1)
        ax.set_title(task + ': ' + launch['task_primary_metrics'][task].split(',')[0], loc='left')
        ax.set_xticks(range(len(rows)), [label(r['declaration']) for r in rows], rotation=25, ha='right', fontsize=7)
        ax.set_ylabel('Accuracy minus matched dense (percentage points)')
        ax.grid(axis='y', alpha=.2)
        ax.spines[['top', 'right']].set_visible(False)
    fig.text(.07, .02, 'Full pinned tasks, zero demonstrations. Paired item intervals use 50,000 draws and the declared-family adjustment;\n'
             'uncertainty is conditional on the three fixed pipelines and the benchmark item-sampling approximation.', fontsize=8)
    fig.tight_layout(rect=(0, .11, 1, 1))
    for extension in ['png', 'svg']:
        fig.savefig(directory / ('tasks.' + extension), dpi=180)
    plt.close(fig)
    (directory / 'provenance.json').write_text(json.dumps({
        'analysis_sha256': digest(source), 'main_launch_sha256': digest(mainpath),
        'plot_source_sha256': digest(Path(__file__)), 'quality_contrast_ids': [r['declaration']['id'] for r in quality],
        'cost_values': cost_values, 'synthetic_oracle_values': oracle_values, 'no_post_result_endpoint_selection': True,
        'all_declared_cost_pairs_rendered': True,
        'dense_reference_quality_and_task_contrasts_rendered': True}, indent=2) + '\n')
    print('MAIN CONFIRMATION FIGURES COMPLETE', flush=True)


if __name__ == '__main__':
    main()
