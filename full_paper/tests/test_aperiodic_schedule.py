import numpy as np
import pytest
from hardware.aperiodic_schedule import schedule,execute,explicit_calendar

@pytest.mark.parametrize('arities,bw', [([1]*8,8),([2]*8,8),([1,2,1,1,2,1,1,2],8),([1,2,1,1,2,1,1,2],4),([1,4,2,1,1,4,2,1],8)])
@pytest.mark.parametrize('tokens',[1,17,33])
def test_finite_wavefront_alignment_and_port_limit(arities,bw,tokens):
    rng=np.random.default_rng(242132);groups=[];start=0
    for a in arities:groups.append(list(range(start,start+a)));start+=a
    w=rng.normal(size=(3,len(groups)));selectors=np.column_stack([rng.integers(a,size=3) for a in arities])
    dense=np.zeros((3,start))
    for c,g in enumerate(groups):dense[np.arange(3),np.array(g)[selectors[:,c]]]=w[:,c]
    inputs=rng.normal(size=(tokens,start));output,cost=execute(w,selectors,groups,inputs,bw)
    np.testing.assert_allclose(output,inputs@dense.T,atol=1e-12,rtol=1e-12)
    assert cost['compute_cycles']+cost['calendar_preload_cycles']<=cost['periodic_compute_cycles']
    assert max(explicit_calendar(arities,cost['issue_cycles']))<=bw

def test_mixed_arity_can_use_nonuniform_starts():
    cost=schedule([1,2,1,1,2,1,1,2],3,128,8)
    assert cost['issue_policy']=='greedy'
    assert len(set(np.diff(cost['issue_cycles'])))>1
    assert cost['compute_cycles']+cost['calendar_preload_cycles']<cost['periodic_compute_cycles']
