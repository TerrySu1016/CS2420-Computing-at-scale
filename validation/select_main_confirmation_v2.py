"""Retain primary frontier controls and add fixed quality-margin comparisons."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from validation.select_main_confirmation import make_selection as primary_selection
from validation.prepare_phase3 import digest


def make_selection(frontier, catalog):
    result = primary_selection(frontier, catalog)
    metrics = {'piqa': 'acc', 'hellaswag': 'acc_norm', 'arc_easy': 'acc_norm'}
    additions = {'opt-125m': .85, 'opt-350m': .90}
    for model, ratio in additions.items():
        short, modelkey = model.replace('-', ''), model.replace('-', '').replace('m', '')
        family = 'heads_ffn|' + str(ratio)
        for work in [r for r in frontier['workloads'] if r['model'] == modelkey]:
            assert any(p['family'] == family for p in work['all_eligible_options']['1']), (model, family)
        if family in result['development_choices'][model]['direct_families']:
            continue
        tag = 'heads_ffn_r' + str(round(ratio * 10000)).zfill(5)
        names = [f'{short}_{tag}_seed{s}' for s in [5, 6, 7]]
        for seed, name in zip([5, 6, 7], names):
            result['endpoint_plans'].append({'name': name, 'model_folder': model, 'method': 'heads_ffn', 'seed': seed,
                'initializer': {'kind': 'heads_ffn', 'budget_ratio': ratio}, 'recovery': {'updates': 0}})
        original = next(d for d in result['claim_decisions'] if d['model_folder'] == model)
        cc = original['candidate_names']
        dense = [short + '_dense'] * 3
        def add(identifier, category, scale, benchmark, candidate, reference, threshold, metric=None):
            declaration = {'id': identifier, 'family': category, 'scale': scale, 'benchmark': benchmark,
                'candidate_names': candidate, 'reference_names': reference, 'threshold': threshold,
                'decision': 'upper_at_most' if scale == 'nll' else 'lower_at_least'}
            if metric:
                declaration['metric'] = metric
            result['primary_contrasts'].append(declaration)
            return identifier
        eligibility = add(short + '_' + tag + '_ppl_eligibility', 'ppl_eligibility', 'nll', 'c4_confirmation', names, dense, 1.10)
        own_tasks = [add(short + '_' + tag + '_' + task + '_vs_dense', 'task_noninferiority', 'accuracy', task,
                         names, dense, -.02, metric) for task, metric in metrics.items()]
        label = short + '_cc_vs_' + tag + '_quality_margin'
        superiority = add(label + '_ppl', 'ppl_superiority', 'nll', 'c4_confirmation', cc, names, 1.)
        pair_tasks = [add(label + '_' + task, 'task_noninferiority', 'accuracy', task, cc, names, -.02, metric)
                      for task, metric in metrics.items()]
        cc_eligibility = next(c['id'] for c in result['primary_contrasts'] if c['family'] == 'ppl_eligibility'
                              and c['candidate_names'] == cc and c['reference_names'] == dense)
        cc_tasks = [c['id'] for c in result['primary_contrasts'] if c['family'] == 'task_noninferiority'
                    and c['candidate_names'] == cc and c['reference_names'] == dense]
        result['primary_cost_pairs'].append({'id': label + '_cost', 'model_folder': model,
                                             'candidate_names': cc, 'reference_names': names})
        result['claim_decisions'].append({'id': label, 'model_folder': model, 'cost_pair_id': label + '_cost',
            'candidate_names': cc, 'reference_names': names,
            'ppl_eligibility_contrast_ids': [cc_eligibility, eligibility], 'ppl_superiority_contrast_id': superiority,
            'task_noninferiority_contrast_ids': sorted(set(cc_tasks + own_tasks + pair_tasks)),
            'primary_for_workloads': [], 'comparison_role': 'prespecified_secondary_quality_margin_control'})
        result['development_choices'][model]['direct_families'].append(family)
        result['development_choices'][model]['direct_families'].sort()
    result['prespecified_quality_margin_controls'] = additions
    result['selection_protocol_extension'] = 'validation/MAIN_QUALITY_MARGIN_CONTROL_EXTENSION.md'
    result['selection_rationale'] += ' Additionally retain fixed secondary head/FFN controls at 0.85 on 125M and 0.90 on 350M; they cannot replace the primary frontier comparator after confirmation.'
    for category, field in [('endpoint_plans', 'name'), ('primary_contrasts', 'id'), ('primary_cost_pairs', 'id')]:
        assert len({r[field] for r in result[category]}) == len(result[category])
    return result


def main():
    output = ROOT / 'validation/main_development_selection.json'
    assert not output.exists() and not (ROOT / 'validation/main_confirmation_launch.json').exists()
    paths = [ROOT / 'validation/results' / p for p in ['refined_development_frontier.json', 'refined_service_sensitivities.json', 'certified_hardware_catalog.json']]
    frontier, services, catalog = [json.loads(p.read_text()) for p in paths]
    assert services['status'] == 'completed' and services['confirmation_opened'] is False
    for record in [frontier, services, catalog]:
        for category in ['source_sha256', 'source_records_sha256']:
            for name, sha in record[category].items():
                assert digest(ROOT / name) == sha, name
    selection = make_selection(frontier, catalog)
    selection.update(created_utc=datetime.now(timezone.utc).isoformat(),
        development_frontier_sha256=digest(paths[0]), development_service_sha256=digest(paths[1]),
        selection_generator_sha256=digest(Path(__file__)))
    selection['hardware_cost_contract']['catalog_sha256'] = digest(paths[2])
    output.write_text(json.dumps(selection, indent=2) + '\n')
    print('EXTENDED MAIN SELECTION', len(selection['endpoint_plans']), digest(output), flush=True)


if __name__ == '__main__':
    main()
