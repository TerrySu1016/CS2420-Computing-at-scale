"""Publication-sized views of every declared family, with unchanged inference."""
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
    assert data['status'] == 'audited' and data['all_declared_evidence_completed']
    launchpath = ROOT / 'validation/main_confirmation_launch.json'
    assert digest(launchpath) == data['main_launch_sha256']
    launch = json.loads(launchpath.read_text())
    plans = {p['name']: p for p in launch['endpoint_plans']}
    decisions = {d['cost_pair_id']: d for d in launch['claim_decisions']}
    roles = {}
    for declaration in decisions.values():
        role = 'primary' if declaration['primary_for_workloads'] else 'secondary'
        for name in declaration['reference_names']:
            assert name not in roles or roles[name] == role
            roles[name] = role
    directory = ROOT / 'validation/figures/main_paper'
    directory.mkdir(parents=True, exist_ok=True)
    outputs, plotted = [], {'quality': [], 'tasks': [], 'cost_pairs': []}
    colors = {'cc_batch_obs': '#2374a6', 'heads_ffn': '#c25c24'}

    def dense_reference(row):
        return all(plans[n]['method'] == 'dense' for n in row['declaration']['reference_names'])

    def candidate(row):
        return plans[row['declaration']['candidate_names'][0]]

    def short_label(row):
        p = candidate(row)
        kind = 'CC' if p['method'] == 'cc_batch_obs' else 'Heads +\nFFN'
        role = '' if kind == 'CC' else '\n' + roles[p['name']]
        return f"{kind}\nr={p['initializer']['budget_ratio']:g}{role}"

    def finish(fig, stem):
        for extension in ['png', 'svg']:
            path = directory / (stem + '.' + extension)
            fig.savefig(path, dpi=200)
            outputs.append(str(path.relative_to(ROOT)))
        plt.close(fig)

    def intervals(ax, rows, nll):
        assert rows and all(r['status'] == 'completed' for r in rows)
        for i, row in enumerate(rows):
            inference = row['inference']
            p = candidate(row)
            color = colors[p['method']]
            estimate = (inference['ppl_geometric_mean_ratio'] if nll else
                        100 * inference['estimate_candidate_minus_reference'])
            bounds = (inference['ppl_ratio_family_95_interval'] if nll else
                      100 * np.asarray(inference['bonferroni_family_95_percentile_interval']))
            points = (inference['per_pipeline_ppl_ratio'] if nll else
                      100 * np.asarray(inference['per_pipeline_delta']))
            ax.plot([i, i], bounds, color=color, lw=1.6)
            ax.scatter(i, estimate, s=23, color=color, zorder=3)
            ax.scatter(i + np.array([-.10, 0, .10]), points,
                       marker='x', s=21, color=color, zorder=4)
        ax.axhline(1.1 if nll else -2., color='#92333b', ls='--', lw=1)
        ax.axhline(1. if nll else 0., color='#777777', ls=':', lw=.8)
        ax.set_xticks(range(len(rows)), [short_label(r) for r in rows], fontsize=8)
        ax.set_xlim(-.4, len(rows) - .5)
        ax.tick_params(axis='y', labelsize=8)
        ax.grid(axis='y', alpha=.18)
        ax.spines[['top', 'right']].set_visible(False)

    allrows = data['inference']['contrasts']
    quality = [r for r in allrows if r['declaration']['scale'] == 'nll' and dense_reference(r)]
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 4.3), sharey=True)
    for ax, model in zip(axes, launch['models']):
        rows = [r for r in quality if candidate(r)['model_folder'] == model]
        assert len(rows) == 3
        intervals(ax, rows, True)
        ax.set_title(model.upper(), fontsize=10, loc='left')
        plotted['quality'].extend(r['declaration']['id'] for r in rows)
    axes[0].set_ylabel('Reserved C4 PPL / dense PPL', fontsize=9)
    fig.suptitle('Frozen independent confirmation: quality', x=.12, ha='left', fontsize=11)
    fig.text(.12, .02, 'Dots: geometric-mean ratios. Crosses, left to right: seeds 5/6/7.\n'
             'Family-wise 95% paired bootstrap intervals; 256 documents, 50,000 draws.\n'
             'Intervals condition on these pipelines. Dashed line: +10% PPL limit.', fontsize=8)
    fig.subplots_adjust(left=.12, right=.98, bottom=.30, top=.84, wspace=.20)
    finish(fig, 'quality')

    for role in ['primary', 'secondary']:
        pairs = [p for p in launch['primary_cost_pairs']
                 if bool(decisions[p['id']]['primary_for_workloads']) == (role == 'primary')]
        assert len(pairs) == 2
        fig, axes = plt.subplots(2, 1, figsize=(7.5, 8.7))
        for ax, model in zip(axes, launch['models']):
            pair = next(p for p in pairs if p['model_folder'] == model)
            rows = sorted([r for r in data['cost_comparisons'] if r['pair_id'] == pair['id']], key=lambda r: r['seed'])
            assert [r['seed'] for r in rows] == [5, 6, 7]
            values = [{w['id']: w for w in r['workloads']} for r in rows]
            for i, workload in enumerate(launch['hardware_cost_contract']['workloads']):
                key = workload['id']
                for offset, field, color, marker, label in [
                    (-.22, 'macro_area_times_logical_cycles_ratio', '#2374a6', 'o', 'Measured cell area times modeled cycles'),
                    (0., 'modeled_cycle_ratio_at_imposed_common_footprint', '#338063', '+', 'Cycle-only: imposed equal area'),
                    (.22, 'perfect_service_oracle_cost_ratio', '#777777', 'x', 'Synthetic free-selection / direct-area case'),
                ]:
                    points = [v[key][field] for v in values]
                    ax.plot([min(points), max(points)], [i + offset] * 2, color=color, lw=1.2)
                    ax.scatter(points, i + offset + np.array([-.04, 0, .04]),
                               s=19, color=color, marker=marker, label=label if i == 0 else None)
            cp, rp = plans[pair['candidate_names'][0]], plans[pair['reference_names'][0]]
            ax.set_title(f"{model.upper()}: CC r={cp['initializer']['budget_ratio']:g} / "
                         f"Heads + FFN r={rp['initializer']['budget_ratio']:g}", fontsize=10, loc='left')
            labels = [(' * ' if w['id'] == launch['hardware_cost_contract']['primary_workload_id'] else '') +
                      f"{w['kind']} {w['length']}, B={w['input_words_per_cycle']}"
                      for w in launch['hardware_cost_contract']['workloads']]
            ax.set_yticks(range(len(labels)), labels, fontsize=8.5)
            ax.invert_yaxis()
            ax.axvline(1., color='#92333b', ls='--', lw=1)
            ax.set_xlabel('CC / direct cost; below 1 favors CC', fontsize=9)
            ax.tick_params(axis='x', labelsize=8)
            ax.grid(axis='x', alpha=.18)
            ax.spines[['top', 'right']].set_visible(False)
            plotted['cost_pairs'].append(pair['id'])
        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc='upper left', bbox_to_anchor=(.23, .966), frameon=False, fontsize=8)
        fig.suptitle(f"{role.capitalize()} comparisons: every workload and pipeline", x=.24, ha='left', fontsize=11)
        fig.text(.24, .018, 'Ranges show pipeline spread, not confidence intervals. Quality is a separate gate.\n'
                 '8×4 physical circuit / 128×128 logical schedule; gray is not achieved hardware.\n'
                 'r: decoder tile budget; B: FP16 words/clock; *: prespecified opportunity case.', fontsize=8)
        fig.subplots_adjust(left=.24, right=.98, bottom=.11, top=.87, hspace=.48)
        finish(fig, 'cost_' + role)

    tasks = list(launch['task_primary_metrics'])
    for model in launch['models']:
        fig, axes = plt.subplots(1, 3, figsize=(7.5, 4.2), sharey=True)
        for ax, task in zip(axes, tasks):
            rows = [r for r in allrows if r['declaration']['scale'] == 'accuracy'
                    and r['declaration']['benchmark'] == task and dense_reference(r)
                    and candidate(r)['model_folder'] == model]
            assert len(rows) == 3
            intervals(ax, rows, False)
            metric = launch['task_primary_metrics'][task].split(',')[0]
            ax.set_title(task + '\n' + metric, fontsize=9, loc='left')
            plotted['tasks'].extend(r['declaration']['id'] for r in rows)
        axes[0].set_ylabel('Accuracy minus dense (percentage points)', fontsize=8.5)
        fig.suptitle(model.upper() + ': full zero-shot downstream tasks', x=.12, ha='left', fontsize=11)
        fig.text(.12, .02, 'Dots: average of fixed pipelines; crosses: seeds 5/6/7.\n'
                 'Family-wise 95% paired item intervals, 50,000 draws; conditional on these pipelines.\n'
                 'Dashed line: −2 pp. A crossing interval does not establish inferiority.', fontsize=8)
        fig.subplots_adjust(left=.12, right=.98, bottom=.31, top=.78, wspace=.18)
        finish(fig, 'tasks_' + model)
    assert len(plotted['quality']) == 6 and len(plotted['tasks']) == 18 and len(plotted['cost_pairs']) == 4
    provenance = {'analysis_sha256': digest(source), 'main_launch_sha256': digest(launchpath),
                  'plot_source_sha256': digest(Path(__file__)), 'plotted': plotted,
                  'selection_rule': 'All declared families, split only by frozen primary/secondary roles.',
                  'statistics_recomputed': False,
                  'outputs_sha256': {p: digest(ROOT / p) for p in outputs}}
    (directory / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf8')
    print('MAIN PAPER FIGURES COMPLETE', len(outputs), flush=True)


if __name__ == '__main__':
    main()
