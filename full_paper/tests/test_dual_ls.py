import torch
from ccpack.dual_ls import row_ls_dual
from ccpack.torch_methods import row_ls

def test_constrained_ls_matches_primal_and_rectangular_oracle():
    torch.set_num_threads(2);g=torch.Generator().manual_seed(407)
    for rank in [12,48]:
        x=torch.randn(96,rank,generator=g)@torch.randn(rank,48,generator=g)
        h=x.T@x/len(x);w=torch.randn(7,48,generator=g)
        for removed in [1,8,24]:
            keep=torch.ones_like(w,dtype=torch.bool)
            for row in range(len(w)):keep[row,torch.randperm(48,generator=g)[:removed]]=False
            dual,d=row_ls_dual(w,h,keep,return_diagnostics=True)
            primal=row_ls(w,h,keep)
            torch.testing.assert_close(dual,primal,rtol=1e-3,atol=3e-4)
            assert d['kept_kkt_relative_residual']<2e-5
            assert d['max_constraint_solve_relative_residual']<2e-5
            assert torch.all(dual[~keep]==0)
            k=keep[0].nonzero().flatten();lam=.01*h.diag().mean().double()
            design=torch.cat([x.double()[:,k]/len(x)**.5,lam.sqrt()*torch.eye(len(k),dtype=torch.float64)])
            target=torch.cat([x.double()@w[0].double()/len(x)**.5,lam.sqrt()*w[0,k].double()])
            oracle=torch.linalg.lstsq(design,target,driver='gelsd').solution
            torch.testing.assert_close(dual[0,k].double(),oracle,rtol=1e-3,atol=3e-4)
