import numpy as np
import pytest
from hardware.generation_cost_core import profile
from validation.audit_unused_candidate_service import selected_arities, saved_cycles


def test_tile_specific_remap_retains_every_consumed_input():
    keep = np.asarray([[0, 1, 1, 0], [0, 1, 0, 1], [1, 0, 1, 0], [0, 1, 1, 0]], dtype=bool)
    rows, omitted, checks = selected_arities(keep, [[0, 1], [2, 3]], row_size=2)
    assert rows == [{'rows': 2, 'arities': [1, 2]}, {'rows': 2, 'arities': [2, 1]}]
    assert omitted == 2 and checks == 8
    with pytest.raises(AssertionError):
        selected_arities(np.ones((2, 4), dtype=bool), [[0, 1], [2, 3]])


def test_no_omission_saves_nothing_and_saturated_stream_can_save_cycles():
    groups = [[2 * j, 2 * j + 1] for j in range(64)]
    op = profile('fc2', 128, 128, groups)
    both = [{'rows': 128, 'arities': [2] * 64}]
    assert saved_cycles(op, both, tokens=128, bandwidth=64, cluster=8) == 0
    one = [{'rows': 128, 'arities': [1] * 64}]
    assert saved_cycles(op, one, tokens=128, bandwidth=64, cluster=8) > 0
    assert saved_cycles(op, one, tokens=1, bandwidth=256, cluster=8) == 0
