from validation.run_main_campaign import campaign_steps


def test_complete_construction_precedes_reserved_evaluation_and_keeps_all_endpoints():
    plans = [{'name': 'dense_' + model, 'model_folder': model, 'seed': None} for model in ['a', 'b']]
    plans += [{'name': f'{model}_{method}_{seed}', 'model_folder': model, 'seed': seed}
              for model in ['a', 'b'] for method in ['cc', 'head'] for seed in [5, 6, 7]]
    steps = campaign_steps({'models': ['a', 'b'], 'seeds': [5, 6, 7], 'endpoint_plans': plans})
    names = [name for name, _, _ in steps]
    seal = names.index('seal_evaluation')
    assert sum(name.endswith('_initializer') for name in names[:seal]) == 12
    assert sum(name.endswith('_moments') for name in names[:seal]) == 6
    assert sum(name.endswith('_scores') for name in names[:seal]) == 6
    for domain in ['cost', 'ppl', 'tasks']:
        assert [name for name in names if name.endswith('_' + domain)] == [p['name'] + '_' + domain for p in plans]
        assert min(names.index(p['name'] + '_' + domain) for p in plans) > seal
    assert max(names.index(p['name'] + '_cost') for p in plans) < min(names.index(p['name'] + '_ppl') for p in plans)
    assert names[-1] == 'analyze'
