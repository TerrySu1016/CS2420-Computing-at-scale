import numpy as np
import pytest
from hardware.row_broadcast_schedule import execute
from hardware.aperiodic_schedule import schedule


@pytest.mark.parametrize('rows,cluster',[(8,1),(8,3),(8,4),(8,8),(17,4),(17,8)])
@pytest.mark.parametrize('tokens,bandwidth',[(1,2),(7,4),(33,8)])
def test_clustered_data_and_partial_sum_alignment(rows,cluster,tokens,bandwidth):
    rng=np.random.default_rng(242136)
    groups=[[0,1],[2],[3,4],[5,6],[7]]
    selectors=np.column_stack([rng.integers(len(g),size=rows) for g in groups])
    weights=rng.normal(size=(rows,len(groups)));x=rng.normal(size=(tokens,8))
    incoming=rng.normal(size=(tokens,rows));expected=incoming.copy()
    for c,g in enumerate(groups):expected+=x[:,np.array(g)[selectors[:,c]]]*weights[:,c]
    observed,cost=execute(weights,selectors,groups,x,bandwidth,cluster,incoming)
    np.testing.assert_array_equal(observed,expected)
    old=schedule(list(map(len,groups)),rows,tokens,bandwidth)
    assert cost['issue_cycles']==old['issue_cycles']
    assert cost['activation_words']==old['activation_words']
    assert old['compute_cycles']-cost['compute_cycles']==rows-(rows+cluster-1)//cluster
    assert cost['peak_output_words_per_cycle']<=rows
