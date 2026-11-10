"""Group-constrained SparseGPT reference, followed externally by exact LS.

Adapted from the pinned Apache-2.0 IST-DASLab/sparsegpt/sparsegpt.py:
sequential Hessian error propagation and within-group mask selection. The only
format extensions are a fixed input permutation and mixed singleton/pair groups.
Blocks end at group boundaries. No adaptive reordering or novelty is claimed.
"""
import torch
from ccpack.cheap_selection import pairs_of


@torch.no_grad()
def group_sparsegpt(weights,covariance,groups,eta=.01,blocksize=128):
    pairs_of(groups,weights.shape[1],weights.device)
    if blocksize<2:raise ValueError('Block must fit a pair')
    order=torch.tensor([i for g in groups for i in g],device=weights.device)
    w=weights[:,order].float().clone();h=covariance[order][:,order].float().clone()
    dead=h.diag()==0;h[dead,dead]=1;w[:,dead]=0
    h.diagonal().add_(eta*h.diag().mean())
    upper=torch.linalg.cholesky(torch.cholesky_inverse(torch.linalg.cholesky(h)),upper=True)
    blocks=[];start=0;length=0;local_groups=[]
    for group in groups:
        size=len(group)
        if length+size>blocksize:
            blocks.append((start,start+length,local_groups));start+=length;length=0;local_groups=[]
        local_groups.append((length,size));length+=size
    if length:blocks.append((start,start+length,local_groups))
    all_keep=torch.ones_like(w,dtype=torch.bool)
    for start,end,block_groups in blocks:
        local=w[:,start:end].clone();u=upper[start:end,start:end]
        qblock=torch.zeros_like(local);errors=torch.zeros_like(local)
        keep=torch.ones_like(local,dtype=torch.bool)
        begin=dict(block_groups)
        for i in range(end-start):
            if begin.get(i)==2:
                score=local[:,i:i+2].square()/u.diag()[i:i+2].square()
                keep.scatter_(1,i+score.argmin(1,keepdim=True),False)
            current=local[:,i];q=current.clone();q[~keep[:,i]]=0
            qblock[:,i]=q;error=(current-q)/u[i,i]
            local[:,i:]-=error[:,None]*u[i,i:][None]
            errors[:,i]=error
        w[:,start:end]=qblock;w[:,end:]-=errors@upper[start:end,end:]
        all_keep[:,start:end]=keep
    original_mask=torch.empty_like(all_keep);original_mask[:,order]=all_keep
    restored=torch.empty_like(w);restored[:,order]=w
    return original_mask,restored.to(weights.dtype)
