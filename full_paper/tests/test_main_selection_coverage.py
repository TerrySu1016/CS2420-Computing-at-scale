from validation.select_main_confirmation import make_selection


def test_workload_specific_stronger_controls_cannot_disappear_from_main_family():
    workloads = []
    for model in ['opt125', 'opt350']:
        for kind, length in [('prefill', 128), ('prefill', 2048), ('decode', 128), ('decode', 2048)]:
            for bw in [64, 128, 256]:
                # Only long, narrow-bandwidth decode chooses the extra control.
                family = 'graph_sensitive|0.9' if (kind, length, bw) == ('decode', 2048, 64) else 'heads_ffn|0.85'
                workloads.append({'model': model, 'kind': kind, 'length': length, 'input_words_per_cycle': bw,
                                  'direct': {'family': family, 'design': 'd'}, 'primary_cc': {'design': 'p'}})
    frontier = {'status': 'audited', 'confirmation_opened': False,
        'lower_structural_boundary_bracketed': {'opt-125m': True, 'opt-350m': True},
        'lower_batch_boundary_bracketed': {'opt-125m': True, 'opt-350m': True},
        'additional_opt125_head_midpoints': dict.fromkeys([.825, .830, .835, .840]),
        'primary_recipe': {'opt125': 'obs_parallel|0.82', 'opt350': 'obs_parallel|0.875'},
        'primary_selection_workload': {'kind': 'prefill', 'length': 128, 'input_words_per_cycle': 256},
        'workloads': workloads}
    catalog = {'status': 'audited', 'designs': [{'id': 'd', 'alpha': 1, 'eligible': True}, {'id': 'p', 'alpha': 2, 'eligible': True}]}
    result = make_selection(frontier, catalog)
    assert len(result['endpoint_plans']) == 20 and len(result['primary_cost_pairs']) == 4
    for model in result['models']:
        plans = [p for p in result['endpoint_plans'] if p['model_folder'] == model]
        for method in ['cc_batch_obs', 'heads_ffn', 'ffn_quadratic']:
            assert [p['seed'] for p in plans if p['method'] == method] == [5, 6, 7]
        assert result['development_choices'][model]['direct_families'] == ['graph_sensitive|0.9', 'heads_ffn|0.85']
    ids = {c['id'] for c in result['primary_contrasts']}
    assert len(ids) == len(result['primary_contrasts'])
    assert all(k in ids for d in result['claim_decisions'] for k in d['ppl_eligibility_contrast_ids'] + d['task_noninferiority_contrast_ids'])
