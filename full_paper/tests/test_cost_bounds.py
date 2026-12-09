import pytest
from ccpack.cost_bounds import routing_allowance,equal_area_mac_threshold

def test_known_bounds_and_zero_saving():
    assert routing_allowance(7542,6246,target_speedup=1.2)==pytest.approx(39)
    assert routing_allowance(7542,6246,unchanged_tiles=120,target_speedup=1.2)==pytest.approx(19)
    assert routing_allowance(4536,4536)==0
    assert routing_allowance(4536,4404,clock_ratio=.98)==pytest.approx(41.28)
    assert equal_area_mac_threshold(100,80,10,5)==pytest.approx(10)
    assert equal_area_mac_threshold(100,100,10,5) is None
