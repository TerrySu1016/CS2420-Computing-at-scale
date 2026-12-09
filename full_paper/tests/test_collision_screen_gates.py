from copy import deepcopy
import pytest
from validation.routing_graph.run_whole_model import summarize as summarize_whole
from validation.routing_graph.run_all_linear import summarize as summarize_all


def method(value):
    return {'evaluation': {d: {'window_nll': [value + (i % 2)*.01 for i in range(16)]}
        for d in ('wikitext_validation', 'c4_historical_development')}}


def test_whole_model_scale_gate_requires_both_models_and_absolute_gain():
    records = [{'model': name, 'methods': {'dense': method(2.), 'partition': method(2.2),
                'sum_difference_four': method(2.05)}} for name in ('opt-125m', 'opt-350m')]
    gate = {'excess_nll_reduction_min': .3, 'absolute_nll_gain_min': .02, 'relative_ppl_increase_max': .2}
    assert summarize_whole(records, gate)['larger_model_software_pilot_eligible']
    assert not summarize_whole(records[:1], gate)['larger_model_software_pilot_eligible']
    small = deepcopy(records)
    for r in small:
        r['methods']['partition'] = method(2.01)
        r['methods']['sum_difference_four'] = method(2.001)
    assert not summarize_whole(small, gate)['larger_model_software_pilot_eligible']


def test_all_linear_gate_uses_best_control_and_rejects_nonfinite_losses():
    data = {'dense': method(2.), 'partition': method(2.4), 'sparsegpt_static': method(2.3),
            'sparsegpt_mask_ls': method(2.2), 'sum_difference_four': method(2.05)}
    gate = {'excess_nll_reduction_min': .3, 'absolute_nll_gain_min': .05, 'relative_ppl_increase_max': .2}
    good = summarize_all(data, gate)
    assert good['other_model_all_linear_pilot_eligible']
    assert all(r['strongest_control'] == 'sparsegpt_mask_ls' for r in good['rows'])
    data['sparsegpt_mask_ls'] = method(2.06)
    assert not summarize_all(data, gate)['other_model_all_linear_pilot_eligible']
    data['sum_difference_four']['evaluation']['wikitext_validation']['window_nll'][0] = float('nan')
    with pytest.raises(ValueError, match='Invalid evaluation'):
        summarize_all(data, gate)
