"""Cheap CC support screens and a two-point shared input-basis screen.

These are experimental adaptations of established quadratic pruning and basis
changes, not claims of a new optimization algorithm. Pair partitions are fixed.
"""
import math
import torch
from torch import nn
from torch.nn import functional as F
from ccpack.dual_ls import row_ls_dual


def pairs_of(groups, n, device):
    if sorted(i for g in groups for i in g) != list(range(n)) or any(len(g) not in (1, 2) for g in groups):
        raise ValueError('Expected a singleton/pair partition')
    return torch.tensor([g for g in groups if len(g) == 2], device=device, dtype=torch.long).reshape(-1, 2)


def pair_mask(w, diagonal, groups):
    pairs = pairs_of(groups, w.shape[1], w.device)
    keep = torch.ones_like(w, dtype=torch.bool)
    if len(pairs):
        score = w[:, pairs].square() * diagonal[pairs]
        loser = pairs[None].expand(len(w), -1, -1).gather(2, score.argmin(2, keepdim=True)).squeeze(2)
        keep.scatter_(1, loser, False)
    return keep


@torch.no_grad()
def diagonal_obs_mask(w, h, groups, eta=.01):
    a = h.float().clone()
    a.diagonal().add_(eta * a.diag().mean())
    c = torch.cholesky_inverse(torch.linalg.cholesky(a))
    return pair_mask(w.float(), c.diag().reciprocal(), groups)


@torch.no_grad()
def parallel_swap_ls(weights, covariance, groups, initial, eta=.01, cap=64):
    """One simultaneous proposal plus exact refit/rowwise rollback.

    A fixed-other-coefficients quadratic ranks exchanges. Their interactions
    are NOT ignored at acceptance: compare the exact refitted row objective.
    Two LS fits total; no serial inverse updates and no global optimum claim.
    """
    w, h = weights.float(), covariance.float()
    a = h.clone(); a.diagonal().add_(eta*h.diag().mean())
    pairs = pairs_of(groups, w.shape[1], w.device)
    before = row_ls_dual(w, h, initial, eta=eta)
    delta = before-w; gradient = delta@a
    removed = pairs[None].expand(len(w), -1, -1).gather(2, (~initial[:, pairs]).long().argmax(2, keepdim=True)).squeeze(2)
    survivors = pairs.sum(1)[None]-removed
    value = before.gather(1, survivors); ga = gradient.gather(1, removed)
    cost = value.square()*a[survivors, survivors]-(value*a[removed, survivors]-ga).square()/a[removed, removed]
    take = min(cap, len(pairs))
    ranking = torch.argsort(cost, dim=1, stable=True)[:, :take]
    proposal = initial.clone()
    selected = cost.gather(1, ranking) < 0
    rr, ss = removed.gather(1, ranking), survivors.gather(1, ranking)
    proposal.scatter_(1, rr, selected)
    proposal.scatter_(1, ss, ~selected)
    after = row_ls_dual(w, h, proposal, eta=eta)
    loss_before = ((delta@a)*delta).sum(1)
    da = after-w; loss_after = ((da@a)*da).sum(1)
    accept = loss_after < loss_before*(1-1e-6)
    keep = torch.where(accept[:, None], proposal, initial)
    fitted = torch.where(accept[:, None], after, before).to(weights.dtype)
    return fitted, keep, {'cap':cap, 'proposed_flips':int(selected.sum()),
        'accepted_rows':int(accept.sum()), 'changed_choices':int((keep!=initial).sum())//2,
        'anchored_before':float(loss_before.sum()),
        'anchored_after':float(torch.where(accept,loss_after,loss_before).sum()),
        'fits':2, 'global_optimum_claimed':False}


def rotate_columns(matrix, pairs):
    """Right-multiply by symmetric orthogonal pair Hadamards (FP32/64)."""
    out = matrix.clone()
    if len(pairs):
        x, y = matrix[:, pairs[:,0]], matrix[:, pairs[:,1]]
        out[:, pairs[:,0]], out[:, pairs[:,1]] = (x+y)/math.sqrt(2), (x-y)/math.sqrt(2)
    return out


@torch.no_grad()
def choose_pair_basis(weights, covariance, groups, eta=.01):
    """Choose identity or a shared 45-degree basis per existing combined pair.

    Selection minimizes summed isolated-pair anchored reconstruction cost.
    Cross-pair interactions enter final LS, not this deliberately cheap proxy.
    Identity's availability guarantees only a proxy improvement, not better PPL.
    """
    dtype = torch.float64 if weights.dtype == torch.float64 else torch.float32
    w, h = weights.to(dtype), covariance.to(dtype)
    pairs = pairs_of(groups,w.shape[1],w.device)
    lam = eta*h.diag().mean(); aa=h[pairs[:,0],pairs[:,0]]+lam
    bb=h[pairs[:,1],pairs[:,1]]+lam; ab=h[pairs[:,0],pairs[:,1]]
    det=aa*bb-ab.square()
    if torch.any(det<=0):raise ValueError('Expected positive definite damped pair moments')
    wa,wb=w[:,pairs[:,0]],w[:,pairs[:,1]]
    cost_identity=torch.minimum(wa.square()*det/bb,wb.square()*det/aa).sum(0)
    va,vb=(wa+wb)/math.sqrt(2),(wa-wb)/math.sqrt(2)
    ha,hb=(aa+bb+2*ab)/2,(aa+bb-2*ab)/2
    cost_rotated=torch.minimum(va.square()*det/hb,vb.square()*det/ha).sum(0)
    chosen=cost_rotated<cost_identity*(1-1e-6)
    rotated=pairs[chosen]
    wr=rotate_columns(w,rotated)
    hr=rotate_columns(rotate_columns(h,rotated).T,rotated).T.contiguous()
    keep=pair_mask(wr,hr.diag()+lam,groups)
    return wr,hr,keep,rotated,{'rotated_pairs':int(chosen.sum()),'combined_pairs':len(pairs),
        'proxy_before':float(cost_identity.sum()),
        'proxy_after':float(torch.minimum(cost_identity,cost_rotated).sum()),
        'extra_additions_per_token':2*int(chosen.sum()),'basis_bits':len(pairs)}


class PairBasisLinear(nn.Module):
    """Reference activation add/sub + fixed sparse-basis dense GEMM emulation.

    NOT an accelerated kernel. Normalization is folded into stored weights.
    Adds are computed then rounded to FP16; folding to a dense original-basis
    weight for evaluation would bypass this deployment rounding and is avoided.
    """
    def __init__(self,original,normalized_weights,pairs):
        super().__init__()
        value=normalized_weights.float().clone()
        if len(pairs): value[:,pairs.flatten()]/=math.sqrt(2)
        self.weight=nn.Parameter(value.to(original.weight.dtype),requires_grad=False)
        self.bias=nn.Parameter(original.bias.detach().clone(),requires_grad=False) if original.bias is not None else None
        self.register_buffer('pairs',pairs.clone())
        self.in_features=original.in_features; self.out_features=original.out_features

    def forward(self,x):
        if len(self.pairs):
            result=x.clone();a=x[...,self.pairs[:,0]].float();b=x[...,self.pairs[:,1]].float()
            result[...,self.pairs[:,0]]=(a+b).to(x.dtype)
            result[...,self.pairs[:,1]]=(a-b).to(x.dtype)
            x=result
        return F.linear(x,self.weight,self.bias)
