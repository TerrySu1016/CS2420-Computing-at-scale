from collections import Counter
import numpy as np
import pytest
from hardware.cc_systolic_replay import ArrayConfig, periodic_cost, projection_cost, rtl_case
from hardware.tiled_weight_stationary import execute_tile


@pytest.mark.parametrize('arities,tokens,ports,partial_ports', [
    ((1, 1, 1, 1), 11, 4, 4), ((2, 1, 2, 1), 11, 4, 4),
    ((2, 2, 0, 0), 7, 2, 4), ((1, 1, 0, 0), 9, 4, 1),
    ((2, 2, 2, 2), 1, 2, 4)])
def test_cost_calendar_matches_independent_event_enumeration(arities, tokens, ports, partial_ports):
    config = ArrayConfig(rows=4, columns=4, input_words=ports, partial_words=partial_ports)
    actual = periodic_cost(arities, tokens, config)
    for ii in range(1, 5):
        arrivals, reads, finishes = Counter(), Counter(), []
        for n in range(tokens):
            for c, a in enumerate(arities):
                arrivals[n*ii+c] += a
            for r in range(4):
                reads[n*ii+r] += 1
                finishes.append(n*ii+r+3)
        if max(arrivals.values()) <= ports and max(reads.values()) <= partial_ports:
            break
    assert actual['initiation_interval'] == ii
    assert actual['compute_cycles'] == max(finishes)+1
    assert actual['activation_words'] == sum(arrivals.values())
    assert actual['partial_read_words'] == sum(reads.values())


def test_stream_schedule_agrees_with_clocked_register_simulator():
    rng = np.random.default_rng(64)
    groups = [[0, 1], [2], [3, 4], [5]]
    selected = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 0, 0, 0]])
    w = rng.normal(size=(3, 4)); x = rng.normal(size=(13, 6))
    initial = rng.normal(size=(13, 3))
    output, report = execute_tile(w, selected, groups, x, initial,
                                  input_ports=4, partial_read_ports=2, partial_write_ports=2)
    cost = periodic_cost((2, 1, 2, 1), 13,
                         ArrayConfig(rows=3, columns=4, input_words=4, partial_words=2))
    assert cost['compute_cycles'] == report['cycles']
    expected = initial.copy()
    for r in range(3):
        expected[:, r] += sum(w[r,c]*x[:,g[selected[r,c]]] for c,g in enumerate(groups))
    np.testing.assert_allclose(output, expected, rtol=1e-12, atol=1e-12)


def test_no_free_candidate_bandwidth_and_padding_is_charged():
    cfg = ArrayConfig(rows=4, columns=4, input_words=4)
    dense = projection_cost(5, 8, None, 20, cfg)
    cc = projection_cost(5, 8, [[0, 1], [2, 3], [4, 5], [6, 7]], 20, cfg, True)
    assert dense['activation_words'] == cc['activation_words'] == 2*8*20
    assert dense['tile_count'] == 4 and cc['tile_count'] == 2
    assert cc['issue_interval_tile_counts'] == {'2': 2}
    assert cc['weight_payload_bits'] == 2*4*4*32
    assert cc['metadata_bits'] > 0 and dense['metadata_bits'] == 0
    assert cc['cold_cycles'] == cc['compute_cycles'] + cc['transport_cycles'] + cc['install_cycles']


def test_rtl_vectors_retain_nonzero_partial_sums_and_row_dependent_choices():
    w = np.array([[1., 2.], [3., 4.]])
    selected = np.array([[0, 0], [1, 0]])
    x = np.array([[5., 7., 11.], [2., 3., 4.]])
    initial = np.full((2, 2), 0.5, dtype=np.float32)
    lines, actual, meta = rtl_case(w, selected, [[0, 1], [2]], x, initial.view(np.uint32), 2)
    expected = np.array([[27.5, 65.5], [10.5, 25.5]], dtype=np.float32)
    np.testing.assert_array_equal(actual.view(np.float32), expected)
    assert len(lines) == meta['cycles'] and meta['checked_fp32_outputs'] == 4


def test_invalid_partition_or_interface_is_rejected():
    with pytest.raises(ValueError):
        projection_cost(2, 2, [[0], [0]], 3, ArrayConfig())
    with pytest.raises(ValueError):
        periodic_cost((2, 2), 2, ArrayConfig(columns=2, input_words=1))
