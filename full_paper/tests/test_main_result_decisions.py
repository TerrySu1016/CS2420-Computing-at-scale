import pytest
from validation.main_result_decisions import declared_decisions


def fixture():
    names = ['cc5', 'cc6', 'cc7', 'direct5', 'direct6', 'direct7']
    main = {'claim_decisions': [{'id': 'case', 'cost_pair_id': 'pair', 'candidate_names': names[:3],
        'reference_names': names[3:], 'ppl_eligibility_contrast_ids': ['eligible'],
        'ppl_superiority_contrast_id': 'compare', 'task_noninferiority_contrast_ids': ['task'],
        'primary_for_workloads': ['work']}], 'ppl_evaluation_order': ['c4'],
        'hardware_cost_contract': {'workloads': [{'id': 'work'}]}}
    inference = {'contrasts': [{'declaration': {'id': key}, 'status': 'completed',
        'point_pass_every_pipeline': True, 'interval_pass_conditional_average': True,
        'inference': {'per_pipeline_ppl_ratio': [.99, .99, .99], 'ppl_ratio_family_95_interval': [.98, .999]}}
        for key in ['eligible', 'compare', 'task']]}
    quality = {name: {'c4': {'point_pass': True}} for name in names}
    costs = [{'pair_id': 'pair', 'seed': seed, 'status': 'completed', 'workloads': [{'id': 'work',
        'macro_area_times_logical_cycles_ratio': .98, 'perfect_service_oracle_cost_ratio': .95}]} for seed in [5, 6, 7]]
    return main, inference, quality, costs


@pytest.mark.parametrize('failure', ['interval', 'task', 'mixed_cost_seed'])
def test_a_point_improvement_does_not_bypass_other_declared_gates(failure):
    main, inference, quality, costs = fixture()
    if failure == 'interval':
        inference['contrasts'][0]['interval_pass_conditional_average'] = False
    elif failure == 'task':
        inference['contrasts'][2]['point_pass_every_pipeline'] = False
    else:
        costs[2]['workloads'][0]['macro_area_times_logical_cycles_ratio'] = 1.01
    result = declared_decisions(main, inference, quality, costs)['comparisons'][0]
    assert result['status'] == 'completed'
    assert not result['workloads'][0]['joint_positive_cross_scale_case']


def test_oracle_loss_cannot_claim_matched_quality_when_quality_fails():
    main, inference, quality, costs = fixture()
    quality['direct7']['c4']['point_pass'] = False
    for row in costs:
        row['workloads'][0].update(macro_area_times_logical_cycles_ratio=1.08, perfect_service_oracle_cost_ratio=1.04)
    result = declared_decisions(main, inference, quality, costs)['comparisons'][0]['workloads'][0]
    assert result['oracle_unfavorable_every_pipeline']
    assert not result['scoped_negative_cost_at_matched_ppl']
    assert not result['free_selection_exclusion_at_matched_ppl']
