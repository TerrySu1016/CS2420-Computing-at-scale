"""Independent check prompted by the unexpectedly strong cheap-OBS result."""
import torch
from ccpack.cheap_selection import diagonal_obs_mask
from tests.test_ls_selection import oracle


def test_inverse_diagonal_is_exact_single_deletion_cost_with_rectangular_ls():
    torch.set_num_threads(2);g=torch.Generator().manual_seed(884)
    x=torch.randn(90,8,generator=g,dtype=torch.float64)
    x[:,0]=x[:,4]+.07*x[:,0]
    w=torch.randn(3,8,generator=g,dtype=torch.float64)
    w[:,0]=2;w[:,1]=1
    h=x.T@x/len(x);a=h+.01*h.diag().mean()*torch.eye(8,dtype=h.dtype)
    predicted=w.square()/torch.linalg.inv(a).diag()
    for j in range(8):
        mask=torch.ones_like(w,dtype=torch.bool);mask[:,j]=False
        _,actual=oracle(w,x,mask,.01)
        torch.testing.assert_close(actual,predicted[:,j],rtol=1e-9,atol=1e-10)
    groups=[[0,1]]+[[j] for j in range(2,8)]
    keep=diagonal_obs_mask(w,h,groups)
    assert torch.all(keep[:,1]) and torch.all(~keep[:,0])
    assert torch.all(w[:,0].square()*h[0,0]>w[:,1].square()*h[1,1])
