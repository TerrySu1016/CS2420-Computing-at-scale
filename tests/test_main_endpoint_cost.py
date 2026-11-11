import copy
import numpy as np
import pytest
from validation.main_endpoint_cost import packed_mapping_check, frozen_cost_rows
from validation.main_cost_layout import build_layout


def fixture_cost():
    config = {'hidden_size': 128, 'ffn_dim': 256, 'num_attention_heads': 2,
              'num_hidden_layers': 1, 'vocab_size': 512}
    shapes = {'0.fc1': [256, 128], '0.fc2': [128, 256],
              **{f'0.self_attn.{n}_proj': [128, 128] for n in ['q', 'k', 'v', 'out']}}
    layout = build_layout(config, shapes, {}, [2])
    contract = {'metric': 'macro_area_times_logical_cycles', 'physical_geometry': [8, 4],
                'logical_geometry': [128, 128], 'clock_period_ns': 10.,
                'scope': 'cross_scale_sensitivity_not_whole_chip', 'primary_workload_id': 'short',
                'workloads': [{'id': 'short', 'kind': 'prefill', 'length': 128, 'input_words_per_cycle': 128}],
                'selected_designs': {'test': {'direct': {'short': 'direct'}, 'packed': {'short': 'packed'}}}}
    direct = {'id': 'direct', 'alpha': 1, 'eligible': True, 'connectivity_certified': True,
              'family': 'broadcast', 'cluster': 4, 'final_area_um2': 150000.,
              'setup_slack_ns': 1., 'hold_slack_ns': .01}
    packed = {**direct, 'id': 'packed', 'alpha': 2, 'final_area_um2': 156000.}
    return layout, contract, {'status': 'audited', 'designs': [direct, packed]}


def test_mapping_includes_irregular_singletons_and_zero_selected_values():
    weight = np.array([[0., 3., 0., 2., 0.], [4., 0., 1., 0., 0.]], dtype=np.float32)
    keep = np.array([[0, 1, 0, 1, 1], [1, 0, 1, 0, 1]], dtype=bool)
    result = packed_mapping_check(weight, keep, [[3, 2], [4], [1, 0]])
    assert result['status'] == 'passed' and result['max_error_to_tolerance'] < 1
    keep[0, 2] = True
    with pytest.raises(ValueError, match='Exactly one'):
        packed_mapping_check(weight, keep, [[3, 2], [4], [1, 0]])


def test_frozen_area_cost_does_not_silently_reselect_a_cheaper_circuit():
    layout, contract, catalog = fixture_cost()
    catalog['designs'].append({**catalog['designs'][0], 'id': 'cheap', 'final_area_um2': 1.})
    row, = frozen_cost_rows(layout, model_folder='test', platform='direct', contract=contract, catalog=catalog)
    assert row['design_id'] == 'direct' and row['primary']
    assert row['macro_area_times_logical_cycles'] == row['cycles'] * 150000.
    assert row['kv_cache_fp16_words'] == 2 * 128 * 64 * 2


@pytest.mark.parametrize('failure', ['wrong_platform', 'uncertified', 'negative_hold', 'missing_workload'])
def test_invalid_frozen_hardware_is_rejected(failure):
    layout, contract, catalog = fixture_cost()
    if failure == 'wrong_platform':
        contract['selected_designs']['test']['direct']['short'] = 'packed'
    elif failure == 'uncertified':
        catalog['designs'][0]['connectivity_certified'] = False
    elif failure == 'negative_hold':
        catalog['designs'][0]['hold_slack_ns'] = -.001
    else:
        contract['selected_designs']['test']['direct'] = {}
    with pytest.raises((AssertionError, ValueError)):
        frozen_cost_rows(layout, model_folder='test', platform='direct', contract=contract, catalog=catalog)
