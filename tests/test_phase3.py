import itertools
import numpy as np
import pytest
import torch
from ccpack.moderate import partial_pairs,InputSelectedLinear,allocate_units,allocation,work_record
from ccpack.core import pack


def test_partial_pair_budgets_and_packed_execution():
    rng=np.random.default_rng(33);w=rng.normal(size=(5,8)).astype('float32')
    score=torch.tensor(abs(w));pairs=[[4,1],[7,0],[5,6],[3,2]]
    previous=None
    for count in range(4,9):
        groups,keep=partial_pairs(score,pairs,count)
        assert len(groups)==count and torch.all(keep.sum(1)==count)
        pair_cost=np.minimum(w[:,np.array(pairs)[:,0]]**2,w[:,np.array(pairs)[:,1]]**2).sum(0)
        expected=sum(sorted(pair_cost)[:8-count])
        actual=float((torch.tensor(w).square()*~keep).sum())
        assert actual==pytest.approx(expected,abs=1e-6)
        if previous is not None:assert torch.all(keep|~previous)
        previous=keep
        packed,_=pack(w,groups,allowed=keep.numpy())
        x=rng.normal(size=(8,7)).astype('float32')
        np.testing.assert_allclose(packed.matmul(x),(w*keep.numpy())@x,atol=1e-6,rtol=1e-5)
    with pytest.raises(ValueError):partial_pairs(score,pairs,3)


def test_compact_channel_operator_matches_full_masked_linear():
    torch.manual_seed(7);original=torch.nn.Linear(9,5).double()
    indices=torch.tensor([8,2,3,0]);w=torch.zeros_like(original.weight)
    w[:,indices]=torch.randn((5,4),dtype=torch.float64)
    compressed=InputSelectedLinear(original,w,indices)
    x=torch.randn((2,4,9),dtype=torch.float64)
    torch.testing.assert_close(compressed(x),torch.nn.functional.linear(x,w,original.bias))
    assert compressed.weight.shape==(5,4)


def test_discrete_allocator_matches_independent_enumeration():
    s=[.2,1.4,.7];units,cost=allocate_units(s,3,5)
    expected=min(sum(a*(u/3)**2 for a,u in zip(s,p)) for p in itertools.product(range(4),repeat=3) if sum(p)==5)
    assert sum(units)==5 and cost==pytest.approx(expected)


def test_aligned_budgets_preserve_value_counts_and_reduce_padded_tiles():
    for rho,uniform_tiles,aligned_tiles in [(.875,4968,4536),(.75,4176,3888)]:
        uniform=work_record(allocation('uniform_cc',rho),'cc')
        for method in ['tile_family_cc','tile_sensitive_cc']:
            sensitivities={k:(i%9+1)/10 for i,k in enumerate(allocation('uniform_cc',rho))}
            aligned=work_record(allocation(method,rho,sensitivities),'cc')
            assert aligned['value_slot_ratio']==uniform['value_slot_ratio']==rho
            assert uniform['tiles']==uniform_tiles and aligned['tiles']==aligned_tiles
            assert aligned['ideal_block_ratio']==pytest.approx(1/rho)
