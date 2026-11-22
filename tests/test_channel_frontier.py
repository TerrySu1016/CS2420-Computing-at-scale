import torch
from ccpack.dual_ls import row_ls_dual
from cluster.gcp.channel_frontier import candidates
from validation.cluster_scale.methods import compress


def test_frontier_agrees_with_existing_budget_and_independent_ls():
    torch.manual_seed(44)
    w,x=torch.randn(4,64),torch.randn(97,64)
    h=x.T@x/len(x)
    previous=None
    for method,fitted,keep,detail in candidates(w,h,widths=(8,16,32)):
        reference=row_ls_dual(w,h,keep)
        torch.testing.assert_close(fitted,reference,rtol=2e-5,atol=2e-6)
        if detail['width']==8:
            old,old_keep,_=compress(w,h,'channel_obs_ls',8)
            assert torch.equal(keep,old_keep)
            torch.testing.assert_close(fitted,old)
        if previous is not None:
            assert torch.all(keep | ~previous)
        previous=keep
