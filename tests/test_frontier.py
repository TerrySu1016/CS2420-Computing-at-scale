import pytest
from ccpack.frontier import cc_counts, graph_widths, graph_tiles, tile_cap
from ccpack.moderate import work_record, allocation


def test_matched_realizable_curve_budgets():
    scores={str(i):1.+i for i in range(12)}
    for rho in [.95,.9,.875,.85,.8,.75,1.]:
        cap=tile_cap(rho)
        cc=work_record(cc_counts(cap),'cc')
        assert cc['tiles']==graph_tiles(graph_widths(cap,scores))==cap
        assert cc['value_slot_ratio']==pytest.approx(cap/5184)


def test_historical_fixed_allocations_preserved():
    for rho in [.875,.75]:
        assert cc_counts(tile_cap(rho))==allocation('tile_family_cc',rho)


def test_adaptive_graph_protects_high_sensitivity():
    widths=graph_widths(tile_cap(.875),{str(i):.01 if i<6 else 10 for i in range(12)})
    assert sum(widths[:6])<sum(widths[6:])
    assert graph_tiles(widths)==4536


def test_off_grid_cap_rejected():
    with pytest.raises(ValueError): cc_counts(4537)
