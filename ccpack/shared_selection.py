"""Shared row supports with explicit original-order mapping; no free FC2 permutation."""
import torch
from ccpack.moderate import partial_pairs


@torch.no_grad()
def shared_mask(score,pairs,count,k,cluster=False):
    if not isinstance(k,int) or k<1 or score.ndim!=2:
        raise ValueError('Invalid row sharing')
    groups,independent=partial_pairs(score,pairs,count)
    m,n=score.shape
    selected=torch.tensor([g for g in groups if len(g)==2],dtype=torch.long,device=score.device).reshape(-1,2)
    if not len(selected):
        return groups,independent,torch.arange(m,device=score.device)
    squared=score[:,selected].square()
    if cluster:
        preference=squared[:,:,0]-squared[:,:,1]
        norm=preference.norm(dim=1,keepdim=True).clamp_min(1e-20)
        vectors=preference/norm
        remaining=torch.ones(m,dtype=torch.bool,device=score.device)
        order=[]
        while remaining.any():
            available=remaining.nonzero().flatten()
            anchor=available[0]
            # Anchor remains explicit even for all-zero vectors or exact ties.
            others=available[available!=anchor]
            rank=torch.argsort((vectors[others]@vectors[anchor]),descending=True,stable=True)
            block=torch.cat((anchor.reshape(1),others[rank[:k-1]]))
            order.extend(block.tolist());remaining[block]=False
        order=torch.tensor(order,dtype=torch.long,device=score.device)
    else:order=torch.arange(m,device=score.device)
    keep=torch.ones_like(score,dtype=torch.bool)
    for start in range(0,m,k):
        rows=order[start:start+k]
        winners=squared[rows].sum(dim=0).argmax(dim=-1)
        losers=selected.gather(1,(1-winners).unsqueeze(-1)).flatten()
        keep[rows[:,None],losers[None,:]]=False
        assert torch.all(keep[rows]==keep[rows[0]])
    assert torch.all(keep.sum(1)==count)
    if k==1:
        assert torch.equal(keep,independent)
    return groups,keep,order


@torch.no_grad()
def shared_ls(weights,covariance,keep,order,k,eta=.01):
    """One exact anchored factorization per common row support, FP32."""
    if k==1:
        from ccpack.dual_ls import row_ls_dual
        return row_ls_dual(weights,covariance,keep,eta=eta,return_diagnostics=True)
    w,h=weights.float(),covariance.float()
    damping=eta*h.diag().mean()
    if damping<=0:raise ValueError('Nonpositive covariance scale')
    a=h.clone();idx=torch.arange(h.shape[0],device=h.device);a[idx,idx]+=damping
    inv=torch.cholesky_inverse(torch.linalg.cholesky(a))
    result=torch.empty_like(w)
    for start in range(0,len(w),k):
        rows=order[start:start+k]
        assert torch.all(keep[rows]==keep[rows[0]])
        removed=(~keep[rows[0]]).nonzero().flatten()
        if not len(removed):result[rows]=w[rows];continue
        sub=inv[removed][:,removed]
        rhs=w[rows][:,removed].T
        z=torch.cholesky_solve(rhs,torch.linalg.cholesky(sub))
        result[rows]=w[rows]-z.T@inv[removed]
    result[~keep]=0
    grad=(result-w)@a
    residual=(grad[keep].norm()/(w@a)[keep].norm().clamp_min(1e-20)).item()
    if residual>=1e-4:raise AssertionError(('LS KKT residual',residual))
    updated=result.to(weights.dtype)
    assert torch.isfinite(updated).all() and torch.all(updated[~keep]==0)
    return updated,{'kept_kkt_relative_residual':residual,'damping':float(damping)}
