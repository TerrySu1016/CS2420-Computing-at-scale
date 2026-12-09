import numpy as np
import pytest
from hardware.weight_stationary_schedule import execute, pack_matrix, schedule_cost


@pytest.mark.parametrize('tokens', [1, 2, 17])
@pytest.mark.parametrize('bandwidth', [4, 8, 16])
def test_clocked_links_match_independent_sparse_matmul(tokens, bandwidth):
    rng = np.random.default_rng(410)
    groups = [[6, 0], [1], [4, 7, 3, 2], [5]]
    weight = rng.normal(size=(5, 8)); keep = np.zeros_like(weight, dtype=bool)
    for group in groups:
        keep[np.arange(5), rng.choice(group, 5)] = True
    weight *= keep
    x = rng.normal(size=(tokens, 8))
    packed, selections = pack_matrix(weight, groups, keep)
    actual, report = execute(packed, selections, groups, x, bandwidth)
    np.testing.assert_allclose(actual, x@weight.T, rtol=1e-12, atol=1e-12)
    assert report['activation_words'] == tokens*8


def test_long_stream_packing_needs_extra_bandwidth_or_bubbles():
    direct = schedule_cost([1]*128, 128, 2048, 128)
    packed = schedule_cost([2]*128, 128, 2048, 128)
    wide = schedule_cost([2]*128, 128, 2048, 256)
    assert direct['initiation_interval'] == wide['initiation_interval'] == 1
    assert packed['initiation_interval'] == 2
    assert packed['compute_cycles'] > direct['compute_cycles']


def test_rejects_mask_leak_and_invalid_partition():
    with pytest.raises(ValueError):
        pack_matrix(np.ones((1, 2)), [[0, 1]], np.array([[True, False]]))
    with pytest.raises(ValueError):
        pack_matrix(np.ones((1, 2)), [[0], [0]], np.ones((1, 2), dtype=bool))
