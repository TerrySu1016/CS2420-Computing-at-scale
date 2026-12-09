"""Partial-pair four-stream LC: shared slope search and constrained ridge LS.

Established inverse-Hessian constrained least squares, applied to the format
specified in validation/lc_20261201/PROTOCOL.md. No quality-dependent tuning.
"""
import time
import torch
from torch import nn
from torch.nn import functional as F


def sync(device):
    if device.type == 'cuda':
        torch.cuda.synchronize(device)


def inverse_metric(h, eta=.01):
    a = h.float().clone()
    a.diagonal().add_(eta * a.diagonal().mean())
    return a, torch.cholesky_inverse(torch.linalg.cholesky(a))


def directions(c):
    d = torch.zeros((len(c), 4, 2), device=c.device, dtype=torch.float32)
    d[:, 0, 0] = d[:, 1, 1] = 1
    d[:, 2:, 0] = 1
    d[:, 2, 1], d[:, 3, 1] = c, -c
    return d


@torch.no_grad()
def search_slopes(w, inverse, pairs, points=41, refined=False):
    """Minimum isolated constraint cost, with deterministic first-min ties."""
    device = w.device
    sync(device); start = time.perf_counter()
    a, b = pairs.T
    waa, wbb = w[:, a].float(), w[:, b].float()
    caa, cbb, cab = inverse[a, a], inverse[b, b], inverse[a, b]
    base = torch.stack((wbb.square()/cbb, waa.square()/caa), -1)
    cc_cost, cc_code = base.min(-1)
    def score(c):
        cp = c[None]
        plus = (cp*waa-wbb).square()/(cp.square()*caa+cbb-2*cp*cab).clamp_min(1e-30)
        minus = (cp*waa+wbb).square()/(cp.square()*caa+cbb+2*cp*cab).clamp_min(1e-30)
        loss, choice = torch.stack((cc_cost, plus, minus), -1).min(-1)
        code = torch.where(choice == 0, cc_code, choice+1)
        return loss.sum(0), code
    best = torch.full((len(pairs),), float('inf'), device=device)
    chosen_c = torch.ones_like(best)
    chosen_code = torch.zeros_like(waa, dtype=torch.long)
    evaluations = 0
    def visit(c):
        nonlocal best, chosen_c, chosen_code, evaluations
        c = c.half().float()  # search the stored, realizable slope
        cost, code = score(c)
        better = cost < best
        best = torch.where(better, cost, best)
        chosen_c = torch.where(better, c, chosen_c)
        chosen_code = torch.where(better[None], code, chosen_code)
        evaluations += 1
    if points < 1 or (refined and points == 1):
        raise ValueError('Refinement requires at least two grid points')
    exponents = torch.zeros(1,device=device) if points == 1 else torch.linspace(-2, 2, points, device=device)
    for exponent in exponents:
        visit(torch.pow(2., exponent).expand(len(pairs)))
    if refined:
        width = 4/(points-1)
        for _ in range(4):
            center = chosen_c.log2().clone()
            for offset in torch.linspace(-width, width, 9, device=device):
                visit(torch.pow(2., (center+offset).clamp(-2, 2)))
            width /= 4
    sync(device)
    return chosen_c.half(), chosen_code, {
        'points': points, 'refined': refined, 'candidate_evaluations': evaluations,
        'search_seconds': time.perf_counter()-start, 'isolated_proxy_sum': float(best.sum()),
        'c_min': float(chosen_c.min()), 'c_max': float(chosen_c.max()),
        'c_boundary_pairs': int(((chosen_c == .25) | (chosen_c == 4)).sum()),
    }


@torch.no_grad()
def fit_constraints(w, a, inverse, pairs, c, codes, batch_rows=8):
    """Exact joint projection, then quantize its physical coefficients."""
    original = w.float()
    p = len(pairs)
    table = directions(c.float())
    d = table[torch.arange(p, device=w.device)[None], codes]
    q = torch.stack((d[..., 1], -d[..., 0]), -1)
    q /= q.norm(dim=-1, keepdim=True)
    ia, ib = pairs.T
    blocks = [inverse[x[:, None], y[None]] for x,y in ((ia,ia),(ia,ib),(ib,ia),(ib,ib))]
    recovered = torch.empty_like(original)
    coefficients = torch.empty((len(w), p), device=w.device, dtype=w.dtype)
    max_residual = 0.
    for start in range(0, len(w), batch_rows):
        end = min(start+batch_rows, len(w))
        qq = q[start:end]
        u, v = qq[..., 0], qq[..., 1]
        gram = (u[:,:,None]*blocks[0]*u[:,None,:] + u[:,:,None]*blocks[1]*v[:,None,:]
                + v[:,:,None]*blocks[2]*u[:,None,:] + v[:,:,None]*blocks[3]*v[:,None,:])
        rhs = (original[start:end, pairs]*qq).sum(-1).unsqueeze(-1)
        z = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
        delta = (z.squeeze(-1)*u) @ inverse[ia] + (z.squeeze(-1)*v) @ inverse[ib]
        result = original[start:end]-delta
        dd = d[start:end]
        coeff = ((result[:, pairs]*dd).sum(-1)/dd.square().sum(-1)).to(w.dtype)
        coefficients[start:end] = coeff
        result = result.to(w.dtype).float()  # singleton coefficient storage
        result[:, pairs] = coeff.float()[...,None]*dd
        recovered[start:end] = result
        max_residual = max(max_residual, float((gram@z-rhs).norm()/rhs.norm().clamp_min(1e-30)))
    error = recovered-original
    objective = (error @ a * error).sum(-1)
    if not torch.isfinite(recovered).all() or not torch.isfinite(objective).all():
        raise FloatingPointError('Nonfinite constrained LC fit')
    return recovered, coefficients, objective, max_residual


@torch.no_grad()
def compress(w, h, groups, keep, points=41, refined=False, method='lc', batch_rows=8):
    device = w.device
    pairs = torch.tensor([g for g in groups if len(g)==2], device=device, dtype=torch.long)
    singles = torch.tensor([g[0] for g in groups if len(g)==1], device=device, dtype=torch.long)
    if not len(pairs):
        raise ValueError('No combined pair')
    if sorted(x for g in groups for x in g) != list(range(w.shape[1])):
        raise ValueError('Groups must partition the input')
    sync(device); started = time.perf_counter()
    a, inverse = inverse_metric(h)
    cc_codes = keep[:, pairs].long().argmax(-1)
    cc_w, cc_coeff, cc_obj, cc_resid = fit_constraints(w,a,inverse,pairs,torch.ones(len(pairs),device=device),cc_codes,batch_rows)
    if method == 'cc':
        c, codes, coefficients, weight, objective = torch.ones(len(pairs),device=device,dtype=w.dtype),cc_codes,cc_coeff,cc_w,cc_obj
        search, fallback, residual = {},len(w),cc_resid
    else:
        c, codes, search = search_slopes(w,inverse,pairs,points,refined)
        weight, coefficients, objective, residual = fit_constraints(w,a,inverse,pairs,c,codes,batch_rows)
        revert = objective > cc_obj
        codes[revert], coefficients[revert], weight[revert], objective[revert] = cc_codes[revert],cc_coeff[revert],cc_w[revert],cc_obj[revert]
        fallback = int(revert.sum())
    sync(device)
    endpoint = dict(pairs=pairs, singles=singles, slopes=c, codes=codes.to(torch.uint8),
                    coefficients=coefficients, singleton_weights=weight[:,singles].to(w.dtype),
                    input_features=w.shape[1], output_features=w.shape[0])
    info = dict(**search, combined_pairs=len(pairs), singleton_columns=len(singles),
                packed_columns=len(groups), fit_seconds=time.perf_counter()-started,
                cc_objective_sum=float(cc_obj.sum()), selected_objective_sum=float(objective.sum()),
                fallback_rows=fallback, output_rows=len(w), max_solve_relative_residual=max(residual,cc_resid),
                mixed_cells=int((codes>=2).sum()), total_paired_cells=codes.numel())
    if info['max_solve_relative_residual'] > 1e-3:
        raise FloatingPointError(f'Inaccurate LS solve: {info}')
    return endpoint,info


class LCLinear(nn.Module):
    """Explicit FP16 four-stream quality reference, not a fast GPU kernel."""
    def __init__(self, endpoint, bias=None):
        super().__init__()
        e = endpoint
        self.in_features, self.out_features = e['input_features'], e['output_features']
        for k in ('pairs','singles','slopes'):
            self.register_buffer(k,e[k].detach().clone())
        coeff=e['coefficients']
        table=torch.zeros((*coeff.shape,4),device=coeff.device,dtype=coeff.dtype)
        table.scatter_(-1,e['codes'].long().unsqueeze(-1),coeff.unsqueeze(-1))
        self.register_buffer('feature_weight',torch.cat((table.flatten(1),e['singleton_weights']),1))
        self.register_buffer('bias',None if bias is None else bias.detach().clone())

    def forward(self,x):
        xa,xb=x[...,self.pairs[:,0]],x[...,self.pairs[:,1]]
        scaled=(xb.float()*self.slopes.float()).to(x.dtype)
        plus=(xa.float()+scaled.float()).to(x.dtype)
        minus=(xa.float()-scaled.float()).to(x.dtype)
        features=torch.cat((torch.stack((xa,xb,plus,minus),-1).flatten(-2),x[...,self.singles]),-1)
        return F.linear(features,self.feature_weight,self.bias)


def decode(endpoint):
    e=endpoint
    d=directions(e['slopes'].float())[torch.arange(len(e['pairs']),device=e['pairs'].device)[None],e['codes'].long()]
    out=torch.zeros((e['output_features'],e['input_features']),device=d.device)
    out[:,e['pairs']]=e['coefficients'].float()[...,None]*d
    out[:,e['singles']]=e['singleton_weights'].float()
    return out
