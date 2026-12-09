"""Affine reconstruction control; bias recovery is established prior work."""
import torch
from ccpack.torch_methods import row_ls


@torch.no_grad()
def affine_row_ls(weights,bias,second_moment,mean,keep,eta=.01):
    """Fit a free intercept with the same raw-moment ridge strength as row_ls.

    Exact fixed-support regularized solution before the stored dtype rounding.
    FLAP uses mean/bias recovery; simultaneous affine LS is a standard control,
    not a claim that bias compensation or this regression identity is novel.
    """
    h=second_moment.float();mu=mean.float()
    centered=(h+h.T)/2-mu[:,None]*mu[None,:]
    raw_scale=h.diag().mean();center_scale=centered.diag().mean()
    if center_scale <= 1e-12:
        updated=weights*keep
    else:
        updated=row_ls(weights,centered,keep,eta=float(eta*raw_scale/center_scale))
    offset=bias.float()+(weights.float()-updated.float())@mu
    return updated,offset.to(bias.dtype)
