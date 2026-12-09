import torch
from ccpack.conditional_packing import conditional_packing
from ccpack.moderate import partial_pairs
from ccpack.dual_ls import row_ls_dual


def test_diagonal_covariance_reduces_to_damped_energy_group_ranking():
    torch.set_num_threads(2);g=torch.Generator().manual_seed(883)
    w=torch.randn(7,12,generator=g);h=torch.diag(torch.rand(12,generator=g)+.2)
    pairs=[[i,i+1] for i in range(0,12,2)];count=8
    groups,mask=partial_pairs(w.abs()*(h.diag()+.01*h.diag().mean()).sqrt(),pairs,count)
    result,found,actual,_,_=conditional_packing(w,h,pairs,count,'conditional_groups')
    assert actual==groups and torch.equal(found,mask)
    torch.testing.assert_close(result,row_ls_dual(w,h,mask))
    for method in ['conditional_groups','obs_parallel']:
        out,keep,groups,_,audit=conditional_packing(w,h,pairs,count,method)
        assert len(groups)==count and sorted(i for q in groups for i in q)==list(range(12))
        assert torch.all(keep.sum(1)==count) and torch.all(out[~keep]==0)
        for q in groups:assert torch.all(keep[:,q].sum(1)==1)
