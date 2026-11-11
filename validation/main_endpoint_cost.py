"""Endpoint-level mapping and frozen implementation-cost checks, without data."""
import math
import numpy as np
from hardware.weight_stationary_schedule import pack_matrix
from validation.main_cost_layout import generation_work


def packed_mapping_check(weight, keep, groups, *, rng_seed=242140):
    """Independently gather each selected input; compare three FP32 matmuls.

    This checks numerical mapping, not RTL arithmetic order, timing, or quality.
    Exact support/partition validation is performed by pack_matrix itself.
    """
    weight = np.asarray(weight, dtype=np.float32)
    packed, choices = pack_matrix(weight, groups, keep)
    inputs = np.random.default_rng(rng_seed).standard_normal((3, weight.shape[1])).astype(np.float32)
    group_map = np.full((len(groups), max(map(len, groups))), -1, dtype=np.int64)
    for index, group in enumerate(groups):
        group_map[index, :len(group)] = group
    selected_inputs = group_map[np.arange(len(groups))[None, :], choices]
    assert np.all(selected_inputs >= 0)
    actual = (inputs[:, selected_inputs] * packed[None, :, :]).sum(axis=-1, dtype=np.float32)
    expected = inputs @ weight.T
    error = np.abs(actual - expected)
    limit = 8e-5 + 4e-4 * np.abs(expected)
    if not np.all(error <= limit):
        raise ValueError('Independent packed-input gather disagrees with dense masked matmul')
    return {'status': 'passed', 'input_probes': 3, 'rng_seed': rng_seed,
            'absolute_tolerance': 8e-5, 'relative_tolerance': 4e-4,
            'max_absolute_error': float(error.max()),
            'max_error_to_tolerance': float((error / limit).max()),
            'full_model_rtl_arithmetic_equivalence': False}


def frozen_cost_rows(layout, *, model_folder, platform, contract, catalog):
    if platform not in ['direct', 'packed']:
        raise ValueError('Unknown endpoint platform')
    assert contract['metric'] == 'macro_area_times_logical_cycles'
    assert contract['physical_geometry'] == [8, 4] and contract['logical_geometry'] == [128, 128]
    assert contract['clock_period_ns'] == 10.0
    assert contract['scope'] == 'cross_scale_sensitivity_not_whole_chip'
    assert catalog['status'] == 'audited'
    designs = {d['id']: d for d in catalog['designs']}
    assert len(designs) == len(catalog['designs'])
    workload_ids = [w['id'] for w in contract['workloads']]
    assert len(workload_ids) == len(set(workload_ids)) and workload_ids
    selected = contract['selected_designs'][model_folder][platform]
    assert set(selected) == set(workload_ids)
    assert contract['primary_workload_id'] in workload_ids
    alpha = 2 if platform == 'packed' else 1
    rows = []
    for workload in contract['workloads']:
        chosen = selected[workload['id']]
        if chosen not in designs:
            raise ValueError('Frozen design absent from certified hardware catalog')
        circuit = designs[chosen]
        if not circuit['eligible'] or not circuit['connectivity_certified'] or circuit['alpha'] != alpha:
            raise ValueError('Frozen design is ineligible or incompatible with the endpoint')
        area = circuit['final_area_um2']
        assert math.isfinite(area) and area > 0
        if circuit['setup_slack_ns'] < 0 or circuit['hold_slack_ns'] < 0:
            raise ValueError('Selected design does not meet the frozen clock')
        work = generation_work(layout, kind=workload['kind'], length=workload['length'],
                               bandwidth=workload['input_words_per_cycle'], cluster=circuit['cluster'])
        rows.append({**workload, **work, 'platform': platform, 'design_id': chosen,
                     'design_family': circuit['family'], 'cluster': circuit['cluster'], 'alpha': alpha,
                     'final_macro_area_um2': area,
                     'macro_area_times_logical_cycles': area * work['cycles'],
                     'primary': workload['id'] == contract['primary_workload_id'],
                     'implementation_selected_before_confirmation': True})
    return rows
