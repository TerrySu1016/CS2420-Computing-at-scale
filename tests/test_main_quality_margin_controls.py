from validation.select_main_confirmation import make_selection as original
from validation.select_main_confirmation_v2 import make_selection


def fixture(first=.825):
    workloads = []
    for model, ratio, extra in [('opt125', first, .85), ('opt350', .875, .9)]:
        for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
            for bandwidth in [64, 128, 256]:
                workloads.append({'model': model, 'kind': kind, 'length': length, 'input_words_per_cycle': bandwidth,
                    'direct': {'family': f'heads_ffn|{ratio}', 'design': 'd'}, 'primary_cc': {'design': 'p'},
                    'all_eligible_options': {'1': [{'family': f'heads_ffn|{ratio}'}, {'family': f'heads_ffn|{extra}'}]}})
    frontier = {'status': 'audited', 'confirmation_opened': False,
        'lower_structural_boundary_bracketed': {'opt-125m': True, 'opt-350m': True},
        'lower_batch_boundary_bracketed': {'opt-125m': True, 'opt-350m': True},
        'additional_opt125_head_midpoints': dict.fromkeys([.825, .83, .835, .84]),
        'primary_recipe': {'opt125': 'obs_parallel|0.82', 'opt350': 'obs_parallel|0.875'},
        'primary_selection_workload': {'kind': 'prefill', 'length': 128, 'input_words_per_cycle': 256},
        'workloads': workloads}
    catalog = {'status': 'audited', 'designs': [{'id': 'd', 'alpha': 1, 'eligible': True}, {'id': 'p', 'alpha': 2, 'eligible': True}]}
    return frontier, catalog


def test_margin_controls_do_not_replace_primary_and_receive_full_contrasts():
    args = fixture()
    base, extended = original(*args), make_selection(*args)
    for category in ['endpoint_plans', 'primary_contrasts', 'primary_cost_pairs', 'claim_decisions']:
        assert all(row in extended[category] for row in base[category])
    assert extended['hardware_cost_contract'] == base['hardware_cost_contract']
    assert len(extended['endpoint_plans']) == 20
    assert len(extended['primary_contrasts']) == 40
    for model in extended['models']:
        assert extended['development_choices'][model]['direct_winner_by_workload'] == base['development_choices'][model]['direct_winner_by_workload']
        row = next(d for d in extended['claim_decisions'] if d['model_folder'] == model and d.get('comparison_role'))
        assert row['primary_for_workloads'] == []
        assert len(row['ppl_eligibility_contrast_ids']) == 2
        assert len(row['task_noninferiority_contrast_ids']) == 9
        plans = {p['name']: p for p in extended['endpoint_plans']}
        assert [plans[n]['seed'] for n in row['reference_names']] == [5, 6, 7]
        ids = {c['id'] for c in extended['primary_contrasts']}
        assert all(key in ids for key in row['ppl_eligibility_contrast_ids'] + row['task_noninferiority_contrast_ids'])


def test_already_primary_margin_control_is_not_duplicated():
    args = fixture(first=.85)
    result = make_selection(*args)
    assert len(result['endpoint_plans']) == 17
    assert sum(d.get('comparison_role') is not None for d in result['claim_decisions']) == 1
    assert len({p['name'] for p in result['endpoint_plans']}) == len(result['endpoint_plans'])
