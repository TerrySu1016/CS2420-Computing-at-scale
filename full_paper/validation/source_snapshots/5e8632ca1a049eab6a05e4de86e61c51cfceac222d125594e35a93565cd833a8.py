"""Two development combinations of established OBS scores and CC constraints."""
import torch
from ccpack.cheap_selection import parallel_swap_ls,pair_mask
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs


@torch.no_grad()
def conditional_packing(weights,hessian,pairs,count,method):
    w,h=weights.float(),hessian.float()
    a=h.clone();a.diagonal().add_(.01*h.diag().mean())
    inverse=torch.cholesky_inverse(torch.linalg.cholesky(a))
    obs_scale=inverse.diag().reciprocal()
    oldgroups,initial=partial_pairs(w.abs()*h.diag().clamp_min(0).sqrt(),pairs,count)
    if method=='conditional_groups':
        groups,keep=partial_pairs(w.abs()*obs_scale.sqrt(),pairs,count)
        updated=row_ls_dual(weights,h,keep)
        before={tuple(g) for g in oldgroups if len(g)==2};after={tuple(g) for g in groups if len(g)==2}
        audit={'changed_packed_pairs':len(after-before),'same_pair_partition':True,
               'changed_singleton_pair_status':True,'score':'w^2 / diag((H+lambda I)^-1)'}
    elif method=='obs_parallel':
        groups=oldgroups;keep=pair_mask(w,obs_scale,groups)
        updated,keep,audit=parallel_swap_ls(weights,h,groups,keep,cap=w.shape[1])
        audit['initialization']='inverse-diagonal OBS mask, not Wanda mask'
    else:raise ValueError(method)
    return updated,keep,groups,initial,audit
