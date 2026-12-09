from hardware.generation_cost_core import profile
from validation.perfect_service_oracle import perfect_service_rows


def test_oracle_is_explicitly_synthetic_and_keeps_frozen_direct_hardware():
    layout = {'ops': [profile('0.fc2', 128, 256, [[j, j + 128] for j in range(128)])],
              'heads': [2], 'last_block': 0, 'decoder_tiles': 1, 'all_linear_tiles': 1}
    contract = {'metric': 'macro_area_times_logical_cycles', 'physical_geometry': [8, 4],
        'logical_geometry': [128, 128], 'clock_period_ns': 10., 'scope': 'cross_scale_sensitivity_not_whole_chip',
        'primary_workload_id': 'short', 'workloads': [{'id': 'short', 'kind': 'prefill', 'length': 128, 'input_words_per_cycle': 128}],
        'selected_designs': {'test': {'direct': {'short': 'frozen'}}}}
    circuit = {'id': 'frozen', 'alpha': 1, 'eligible': True, 'connectivity_certified': True,
        'family': 'broadcast', 'cluster': 4, 'final_area_um2': 150000., 'setup_slack_ns': 1., 'hold_slack_ns': .01}
    catalog = {'status': 'audited', 'designs': [circuit, {**circuit, 'id': 'later_cheaper', 'final_area_um2': 1.}]}
    row, = perfect_service_rows(layout, model_folder='test', contract=contract, catalog=catalog)
    assert row['design_id'] == 'frozen' and row['final_macro_area_um2'] == 150000.
    assert row['platform'] == 'synthetic_free_selection_oracle' and row['empirical_implementation'] is False
    assert row['macro_area_times_logical_cycles'] == row['cycles'] * 150000.
