import math
import torch
from ccpack.cheap_selection import parallel_swap_ls,choose_pair_basis,rotate_columns,PairBasisLinear


def test_parallel_proposals_remain_feasible_and_improve_independent_objective():
    torch.set_num_threads(2);gen=torch.Generator().manual_seed(880)
    x=torch.randn(100,16,generator=gen)@torch.randn(16,24,generator=gen)
    w=torch.randn(9,24,generator=gen);h=x.T@x/len(x)
    groups=[[2*i,2*i+1] for i in range(8)]+[[i] for i in range(16,24)]
    keep=torch.ones_like(w,dtype=torch.bool);keep[:,1:16:2]=False
    out,mask,audit=parallel_swap_ls(w,h,groups,keep,cap=8)
    from tests.test_ls_selection import oracle
    _,before=oracle(w.double(),x.double(),keep,.01)
    _,after=oracle(w.double(),x.double(),mask,.01)
    assert torch.all(after<=before+1e-5)
    assert torch.all(mask[:,:16].reshape(9,8,2).sum(-1)==1)
    assert torch.all(out[~mask]==0) and audit['fits']==2


def test_pair_basis_is_orthogonal_and_runtime_matches_explicit_transform():
    gen=torch.Generator().manual_seed(881)
    x=torch.randn(70,6,generator=gen,dtype=torch.float64)
    w=torch.randn(5,6,generator=gen,dtype=torch.float64);w[:,1]=w[:,0]
    h=x.T@x/len(x);groups=[[0,1],[2,3],[4],[5]]
    wr,hr,keep,pairs,audit=choose_pair_basis(w,h,groups)
    assert [0,1] in pairs.tolist() and audit['proxy_after']<=audit['proxy_before']
    xr=rotate_columns(x,pairs)
    torch.testing.assert_close(wr@xr.T,w@x.T)
    torch.testing.assert_close(hr,xr.T@xr/len(x))
    # Direct operation tests nonzero bias, non-contiguous pair locations and
    # arbitrary leading dimensions, rather than a folded evaluation shortcut.
    layer=torch.nn.Linear(6,5).double()
    module=PairBasisLinear(layer,wr,pairs)
    expected=torch.nn.functional.linear(xr,wr,layer.bias)
    torch.testing.assert_close(module(x),expected,rtol=1e-6,atol=1e-6)
