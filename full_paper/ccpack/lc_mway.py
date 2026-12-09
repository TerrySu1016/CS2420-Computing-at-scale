"""Fixed-scale multi-column LC with exact joint constrained reconstruction.

Each cell selects an axis or a full signed sum of its group's inputs.
This is an ablation of the group size, not a new least-squares principle.
"""
import itertools
import math
import time

import torch
from torch import nn
from torch.nn import functional as F

from ccpack.linear_combination import compress as pair_compress
from ccpack.linear_combination import inverse_metric, sync


def dictionary(size, device=None, dtype=torch.float32):
    if not 2 <= size <= 8:
        raise ValueError("Combined groups must have size 2 through 8")
    signs = [[1, *s] for s in itertools.product((1, -1), repeat=size-1)]
    return torch.cat((torch.eye(size, device=device, dtype=dtype),
                      torch.tensor(signs, device=device, dtype=dtype)))


@torch.no_grad()
def choose_codes(w, inverse, groups, group_batch=16):
    """Best isolated rank-one group direction under the inverse metric."""
    size = groups.shape[1]
    table = dictionary(size, w.device)
    codes = torch.empty((len(w), len(groups)), device=w.device, dtype=torch.long)
    proxy = 0.0
    for start in range(0, len(groups), group_batch):
        gg = groups[start:start+group_batch]
        sub = inverse[gg[:, :, None], gg[:, None, :]]
        metric = torch.cholesky_inverse(torch.linalg.cholesky(sub))
        wg = w.float()[:, gg]
        wk = torch.einsum("mgk,gkl->mgl", wg, metric)
        numerator = torch.einsum("mgk,ck->mgc", wk, table).square()
        denominator = torch.einsum("ck,gkl,cl->gc", table, metric, table)
        gain, best = (numerator/denominator.clamp_min(1e-30)).max(-1)
        codes[:, start:start+len(gg)] = best
        proxy += float(((wk*wg).sum(-1)-gain).clamp_min(0).sum())
    return codes, proxy


def sparse_constraints(buckets, rows, device):
    """Two nonzeros per constraint, including axis and partial-group codes."""
    ia, ib, qa, qb = [], [], [], []
    for bucket in buckets:
        gg, codes = bucket['groups'], bucket['codes'].long()
        size = gg.shape[1]
        d = dictionary(size, device)[codes]
        pivot = d.abs().argmax(-1)
        candidates = torch.arange(size, device=device).expand(rows, len(gg), size)
        other = candidates[candidates != pivot[..., None]].reshape(rows, len(gg), size-1)
        group_rows = gg[None].expand(rows, -1, -1)
        left = group_rows.gather(-1, other)
        right = group_rows.gather(-1, pivot[..., None]).expand_as(left)
        ratio = d.gather(-1, other)/d.gather(-1, pivot[..., None])
        norm = (1+ratio.square()).sqrt()
        ia.append(left.flatten(1)); ib.append(right.flatten(1))
        qa.append((1/norm).flatten(1)); qb.append((-ratio/norm).flatten(1))
    return [torch.cat(parts, 1) for parts in (ia, ib, qa, qb)]


@torch.no_grad()
def fit(w, a, inverse, buckets, singles, batch_rows=4):
    """Exact quadratic projection with sparse constraint normals."""
    ia, ib, qa, qb = sparse_constraints(buckets, len(w), w.device)
    recovered = torch.empty_like(w, dtype=torch.float32)
    max_residual = 0.0
    for start in range(0, len(w), batch_rows):
        end = min(start+batch_rows, len(w))
        aa, bb, u, v = (t[start:end] for t in (ia, ib, qa, qb))
        gram = inverse[aa[:, :, None], aa[:, None, :]]*u[:, :, None]*u[:, None, :]
        gram += inverse[aa[:, :, None], bb[:, None, :]]*u[:, :, None]*v[:, None, :]
        gram += inverse[bb[:, :, None], aa[:, None, :]]*v[:, :, None]*u[:, None, :]
        gram += inverse[bb[:, :, None], bb[:, None, :]]*v[:, :, None]*v[:, None, :]
        original = w[start:end].float()
        rhs = (original.gather(1, aa)*u+original.gather(1, bb)*v).unsqueeze(-1)
        z = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
        delta = torch.bmm((z.squeeze(-1)*u).unsqueeze(1), inverse[aa]).squeeze(1)
        delta += torch.bmm((z.squeeze(-1)*v).unsqueeze(1), inverse[bb]).squeeze(1)
        recovered[start:end] = original-delta
        residual = float((gram@z-rhs).norm()/rhs.norm().clamp_min(1e-30))
        max_residual = max(max_residual, residual)
    coeffs = []
    for b in buckets:
        d = dictionary(b['groups'].shape[1], w.device)[b['codes'].long()]
        beta = ((recovered[:, b['groups']]*d).sum(-1)/d.square().sum(-1)).to(w.dtype)
        coeffs.append(beta)
        recovered[:, b['groups']] = beta.float()[..., None]*d
    recovered[:, singles] = recovered[:, singles].to(w.dtype).float()
    error = recovered-w.float()
    objective = (error@a*error).sum(-1)
    if not torch.isfinite(recovered).all() or not torch.isfinite(objective).all() or max_residual > 1e-3:
        raise FloatingPointError(f"Invalid multi-column fit: residual={max_residual}")
    return recovered, coeffs, objective, max_residual


def pair_endpoint(e):
    return dict(buckets=[dict(groups=e['pairs'], codes=e['codes'], coefficients=e['coefficients'])],
                singles=e['singles'], singleton_weights=e['singleton_weights'],
                input_features=e['input_features'], output_features=e['output_features'])


@torch.no_grad()
def compress(w, h, groups, keep, batch_rows=4):
    """Row fallback matches the original LC rule, including quantization."""
    if sorted(i for group in groups for i in group) != list(range(w.shape[1])):
        raise ValueError("Groups must partition all input columns")
    largest = max(map(len, groups))
    if largest == 2:
        e, info = pair_compress(w, h, groups, keep, points=1, batch_rows=batch_rows)
        return pair_endpoint(e), {**info, 'exact_pair_reference': True}
    if not 2 < largest <= 8:
        raise ValueError("Invalid maximum group size")
    sync(w.device); started = time.perf_counter()
    a, inverse = inverse_metric(h)
    singles = torch.tensor([g[0] for g in groups if len(g) == 1], device=w.device, dtype=torch.long)
    buckets, cc_buckets, proxy = [], [], 0.0
    search_start = time.perf_counter()
    for size in range(2, largest+1):
        selected = [g for g in groups if len(g) == size]
        if not selected:
            continue
        gg = torch.tensor(selected, device=w.device, dtype=torch.long)
        codes, cost = choose_codes(w, inverse, gg)
        proxy += cost
        buckets.append(dict(groups=gg, codes=codes))
        assert torch.all(keep[:, gg].sum(-1) == 1)
        cc_buckets.append(dict(groups=gg, codes=keep[:, gg].long().argmax(-1)))
    sync(w.device); search_seconds = time.perf_counter()-search_start
    cc_w, cc_coeff, cc_obj, cc_res = fit(w, a, inverse, cc_buckets, singles, batch_rows)
    lc_w, lc_coeff, objective, lc_res = fit(w, a, inverse, buckets, singles, batch_rows)
    revert = objective > cc_obj
    lc_w[revert] = cc_w[revert]
    objective[revert] = cc_obj[revert]
    for b, cc, beta, cbeta in zip(buckets, cc_buckets, lc_coeff, cc_coeff):
        b['codes'][revert] = cc['codes'][revert]
        beta[revert] = cbeta[revert]
        b['codes'] = b['codes'].to(torch.uint8)
        b['coefficients'] = beta
    endpoint = dict(buckets=buckets, singles=singles, singleton_weights=lc_w[:, singles].to(w.dtype),
                    input_features=w.shape[1], output_features=w.shape[0])
    sync(w.device)
    info = dict(fit_seconds=time.perf_counter()-started, search_seconds=search_seconds,
                isolated_proxy_sum=proxy, cc_objective_sum=float(cc_obj.sum()),
                selected_objective_sum=float(objective.sum()), fallback_rows=int(revert.sum()),
                output_rows=len(w), packed_columns=len(groups),
                max_solve_relative_residual=max(cc_res, lc_res),
                mixed_cells=sum(int((b['codes'] >= b['groups'].shape[1]).sum()) for b in buckets),
                total_paired_cells=sum(b['codes'].numel() for b in buckets), exact_pair_reference=False)
    return endpoint, info


def decode(e):
    w = torch.zeros((e['output_features'], e['input_features']), device=e['singleton_weights'].device)
    w[:, e['singles']] = e['singleton_weights'].float()
    for b in e['buckets']:
        table = dictionary(b['groups'].shape[1], w.device)
        w[:, b['groups']] = b['coefficients'].float()[..., None]*table[b['codes'].long()]
    return w


def streams(x, groups):
    """Actual prefix-bank arithmetic: round at every FP16 addition."""
    inputs = x[..., groups]
    prefix = inputs[..., :1]
    for j in range(1, groups.shape[1]):
        value = inputs[..., j:j+1]
        plus = (prefix.float()+value.float()).to(x.dtype)
        minus = (prefix.float()-value.float()).to(x.dtype)
        prefix = torch.stack((plus, minus), -1).flatten(-2)
    return torch.cat((inputs, prefix), -1)


class MwayLCLinear(nn.Module):
    """Explicit candidate-bank quality reference, not a fast GPU kernel."""
    def __init__(self, endpoint, bias=None):
        super().__init__()
        e = endpoint
        self.in_features, self.out_features = e['input_features'], e['output_features']
        self.sizes = []
        weights = []
        for i, b in enumerate(e['buckets']):
            size = b['groups'].shape[1]; self.sizes.append(size)
            self.register_buffer(f'groups_{i}', b['groups'].detach().clone())
            beta = b['coefficients']
            table = torch.zeros((*beta.shape, size+2**(size-1)), device=beta.device, dtype=beta.dtype)
            table.scatter_(-1, b['codes'].long().unsqueeze(-1), beta.unsqueeze(-1))
            weights.append(table.flatten(1))
        weights.append(e['singleton_weights'])
        self.register_buffer('feature_weight', torch.cat(weights, 1))
        self.register_buffer('singles', e['singles'].detach().clone())
        self.register_buffer('bias', None if bias is None else bias.detach().clone())

    def forward(self, x):
        features = [streams(x, getattr(self, f'groups_{i}')).flatten(-2) for i in range(len(self.sizes))]
        features.append(x[..., self.singles])
        return F.linear(torch.cat(features, -1), self.feature_weight, self.bias)


def cost_counts(e):
    """Analytical costs for the specified full prefix bank, not physical area."""
    m, n = e['output_features'], e['input_features']
    hist = {'1': len(e['singles'])}
    selectors = adds = max_depth = candidates = 0
    for b in e['buckets']:
        size, count = b['groups'].shape[1], len(b['groups'])
        hist[str(size)] = count
        width = size+2**(size-1)
        candidates += count*width
        selectors += m*count*math.ceil(math.log2(width))
        adds += count*(2**size-2)
        max_depth = max(max_depth, size-1)
    packed = sum(hist.values())
    return dict(group_size_histogram=hist, packed_columns=packed, coefficient_bits=16*m*packed,
                direction_bits_minimum=selectors, input_map_bits=n*math.ceil(math.log2(n)),
                candidate_streams=candidates+len(e['singles']), prefix_adds_per_token=adds,
                preadd_max_dependent_stages=max_depth, original_input_words_per_token=n,
                scope='Analytical full prefix bank counts; excludes group flags/alignment/buffers and is not synthesized area or measured speedup.')
