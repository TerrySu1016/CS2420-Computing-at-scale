"""Make a reviewable final selection from complete development audits only."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.prepare_phase3 import digest


def make_selection(frontier, catalog):
    assert frontier['status'] == 'audited' and frontier['confirmation_opened'] is False
    assert all(frontier['lower_structural_boundary_bracketed'].values())
    assert all(frontier['lower_batch_boundary_bracketed'].values())
    assert len(frontier['additional_opt125_head_midpoints']) == 4
    assert catalog['status'] == 'audited'
    designs = {d['id']: d for d in catalog['designs']}
    seeds, models = [5, 6, 7], ['opt-125m', 'opt-350m']
    plans, contrasts, pairs, decisions, selections = [], [], [], [], {}
    def tag(family):
        method, ratio = family.split('|')
        return method + '_r' + str(round(float(ratio) * 10000)).zfill(5)
    def add_plans(model, method, ratio, label):
        short = model.replace('-', '')
        names = []
        for seed in seeds:
            name = f'{short}_{label}_seed{seed}'
            names.append(name)
            plans.append({'name': name, 'model_folder': model, 'method': method, 'seed': seed,
                          'initializer': {'kind': method, 'budget_ratio': ratio}, 'recovery': {'updates': 0}})
        return names
    def contrast(identifier, family, scale, benchmark, candidate, reference, threshold, metric=None):
        row = {'id': identifier, 'family': family, 'scale': scale, 'benchmark': benchmark,
               'candidate_names': candidate, 'reference_names': reference, 'threshold': threshold,
               'decision': 'upper_at_most' if scale == 'nll' else 'lower_at_least'}
        if metric:
            row['metric'] = metric
        # An identical task comparison must not be counted twice if dense is
        # also a winning direct comparator for one model/workload.
        for previous in contrasts:
            if {k: v for k, v in previous.items() if k != 'id'} == {k: v for k, v in row.items() if k != 'id'}:
                return previous['id']
        contrasts.append(row)
        return identifier
    metrics = {'piqa': 'acc,none', 'hellaswag': 'acc_norm,none', 'arc_easy': 'acc_norm,none'}
    workloads = []
    selected_designs = {}
    primary_id = 'prefill_128_b256'
    for model, model_key in zip(models, ['opt125', 'opt350']):
        short = model.replace('-', '')
        rows = [r for r in frontier['workloads'] if r['model'] == model_key]
        assert len(rows) == 12
        dense_name = short + '_dense'
        dense_names = [dense_name] * 3
        plans.append({'name': dense_name, 'model_folder': model, 'method': 'dense', 'seed': None,
                      'initializer': {'kind': 'dense', 'budget_ratio': 1.0}, 'recovery': {'updates': 0}})
        cc_family = frontier['primary_recipe'][model_key]
        assert cc_family.startswith('obs_parallel|')
        cc_names = add_plans(model, 'cc_batch_obs', float(cc_family.split('|')[1]), tag(cc_family))
        refs = {}
        for family in sorted({r['direct']['family'] for r in rows}):
            if family.split('|')[0] == 'dense':
                refs[family] = dense_names
            else:
                method = {'heads_ffn': 'heads_ffn', 'graph_sensitive': 'ffn_quadratic'}[family.split('|')[0]]
                refs[family] = add_plans(model, method, float(family.split('|')[1]), tag(family))
        quality_ids, task_ids = {}, {}
        for family, names in [(cc_family, cc_names), *refs.items()]:
            if names == dense_names:
                continue
            label = short + '_' + tag(family)
            quality_ids[family] = contrast(label + '_ppl_eligibility', 'ppl_eligibility', 'nll',
                'c4_confirmation', names, dense_names, 1.10)
            task_ids[family] = [contrast(label + '_' + task + '_vs_dense', 'task_noninferiority',
                'accuracy', task, names, dense_names, -0.02, metric.split(',')[0]) for task, metric in metrics.items()]
        selected_designs[model] = {'direct': {}, 'packed': {}}
        for row in rows:
            identifier = f"{row['kind']}_{row['length']}_b{row['input_words_per_cycle']}"
            if model == models[0]:
                workloads.append({'id': identifier, **{k: row[k] for k in ['kind', 'length', 'input_words_per_cycle']}})
            for platform, field, alpha in [('direct', 'direct', 1), ('packed', 'primary_cc', 2)]:
                chosen = row[field]['design']
                assert designs[chosen]['eligible'] and designs[chosen]['alpha'] == alpha
                selected_designs[model][platform][identifier] = chosen
        assert primary_id in selected_designs[model]['direct']
        for family, names in refs.items():
            label = short + '_cc_vs_' + (tag(family) if names != dense_names else 'dense')
            pair_id = label + '_cost'
            pairs.append({'id': pair_id, 'model_folder': model, 'candidate_names': cc_names, 'reference_names': names})
            comparative = contrast(label + '_ppl', 'ppl_superiority', 'nll', 'c4_confirmation', cc_names, names, 1.0)
            direct_tasks = [contrast(label + '_' + task, 'task_noninferiority', 'accuracy', task,
                cc_names, names, -0.02, metric.split(',')[0]) for task, metric in metrics.items()]
            decisions.append({'id': label, 'model_folder': model, 'cost_pair_id': pair_id,
                'candidate_names': cc_names, 'reference_names': names,
                'ppl_eligibility_contrast_ids': [quality_ids[cc_family]] + ([] if names == dense_names else [quality_ids[family]]),
                'ppl_superiority_contrast_id': comparative,
                'task_noninferiority_contrast_ids': sorted(set(task_ids[cc_family] + task_ids.get(family, []) + direct_tasks)),
                'primary_for_workloads': [f"{r['kind']}_{r['length']}_b{r['input_words_per_cycle']}" for r in rows if r['direct']['family'] == family]})
        selections[model] = {'candidate_family': cc_family, 'direct_families': sorted(refs),
                             'direct_winner_by_workload': {f"{r['kind']}_{r['length']}_b{r['input_words_per_cycle']}": r['direct']['family'] for r in rows}}
    assert len({p['name'] for p in plans}) == len(plans)
    assert len(workloads) == len({r['id'] for r in workloads}) == 12
    return {'status': 'selected_on_development', 'models': models, 'seeds': seeds,
        'endpoint_plans': plans, 'primary_contrasts': contrasts, 'primary_cost_pairs': pairs,
        'claim_decisions': decisions, 'development_choices': selections,
        'quality_dense_ratio_limit': 1.10, 'task_noninferiority_margin': -0.02,
        'cost_ratio_strict_upper_threshold': 1.0,
        'ppl_evaluation_order': ['c4_confirmation', 'wikitext2_test', 'c4_official_validation'],
        'task_primary_metrics': metrics, 'task_num_fewshot': 0,
        'primary_selection_workload': frontier['primary_selection_workload'],
        'claim_scope': 'cross_scale_feasibility_boundary_not_whole_chip_acceleration',
        'selection_rationale': 'Choose the minimum worst-development-seed batch cost at the predeclared short/high-bandwidth opportunity workload; retain every direct family winning any of the twelve development workloads. No confirmation scores are available.',
        'numerical_recipe': {'grouping': 'original RIA alpha-2 pairs', 'survivor_rule': 'OBS-initialized parallel exchange with rowwise rollback',
                             'ls_refits': 2, 'allocation': 'original four-document KL sensitivity and tile-aware rule',
                             'calibration_documents_per_pipeline': 128, 'sequence_length': 2048,
                             'support_cleanup': False, 'gradient_recovery_updates': 0},
        'hardware_cost_contract': {'metric': 'macro_area_times_logical_cycles', 'physical_geometry': [8, 4],
            'logical_geometry': [128, 128], 'clock_period_ns': 10.0,
            'scope': 'cross_scale_sensitivity_not_whole_chip',
            'area_definition': 'post_repair_standard_cell_instance_area_excludes_whitespace_and_memories',
            'physical_die_side_um': 796,
            'oracle_area_assumption': 'selected_measured_direct_cell_area_not_a_proven_global_lower_bound',
            'catalog_path': 'validation/results/certified_hardware_catalog.json',
            'workloads': workloads, 'primary_workload_id': primary_id, 'selected_designs': selected_designs}}


def main():
    output = ROOT / 'validation/main_development_selection.json'
    assert not output.exists() and not (ROOT / 'validation/main_confirmation_launch.json').exists()
    frontpath = ROOT / 'validation/results/refined_development_frontier.json'
    servicepath = ROOT / 'validation/results/refined_service_sensitivities.json'
    catalogpath = ROOT / 'validation/results/certified_hardware_catalog.json'
    frontier, services, catalog = [json.loads(p.read_text()) for p in [frontpath, servicepath, catalogpath]]
    assert services['status'] == 'completed' and services['confirmation_opened'] is False
    for record in [frontier, services, catalog]:
        for category in ['source_sha256', 'source_records_sha256']:
            for name, sha in record[category].items():
                assert digest(ROOT / name) == sha, name
    selection = make_selection(frontier, catalog)
    selection.update(created_utc=datetime.now(timezone.utc).isoformat(),
        development_frontier_sha256=digest(frontpath), development_service_sha256=digest(servicepath),
        selection_generator_sha256=digest(Path(__file__)))
    selection['hardware_cost_contract']['catalog_sha256'] = digest(catalogpath)
    output.write_text(json.dumps(selection, indent=2) + '\n')
    print('MAIN SELECTION READY FOR REVIEW', len(selection['endpoint_plans']), len(selection['primary_contrasts']), flush=True)
    print(json.dumps(selection['development_choices'], indent=2), flush=True)


if __name__ == '__main__':
    main()
