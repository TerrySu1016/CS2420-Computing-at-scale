"""Development-only, fixed-density CC with a budget of independently selected rows.

Pairing, second-order pair costs and fixed-support LS are established components.
The tested restriction gives e rows per k-row block independent 1:2 choices;
the remaining rows share one choice per pair. Exception identities are fixed
across all pairs of that block. This is not per-cell irregular exception routing.
"""
import math
import torch


@torch.no_grad()
def isolated_pair_costs(weights, covariance, groups, eta=0.01):
    """Costs for retaining candidate 0 or 1 after isolated anchored pair LS.

These costs ignore correlations between pairs. Full-layer LS is separate.
"""
    dtype = torch.float64 if weights.dtype == torch.float64 else torch.float32
    w, h = weights.to(dtype), covariance.to(dtype)
    m, n = w.shape
    flat = [j for g in groups for j in g]
    if sorted(flat) != list(range(n)) or any(len(g) not in (1, 2) for g in groups):
        raise ValueError('Groups must partition the inputs into singletons/pairs')
    if h.shape != (n, n) or eta <= 0 or not torch.isfinite(w).all() or not torch.isfinite(h).all():
        raise ValueError('Invalid weights, moments or damping')
    pairs = torch.tensor([g for g in groups if len(g) == 2], device=w.device,
                         dtype=torch.long).reshape(-1, 2)
    if not len(pairs):
        return pairs, torch.empty((m, 0, 2), dtype=dtype, device=w.device)
    lam = eta * h.diag().mean()
    a, b = pairs[:, 0], pairs[:, 1]
    aa, bb, ab = h[a, a] + lam, h[b, b] + lam, h[a, b]
    det = aa * bb - ab.square()
    if lam <= 0 or torch.any(det <= 0):
        raise ValueError('Damped pair moments must be positive definite')
    # Remove b when retaining a, and conversely. Normalization is E[x x^T].
    costs = torch.stack((w[:, b].square() * det / aa,
                         w[:, a].square() * det / bb), dim=-1)
    return pairs, costs


@torch.no_grad()
def row_exception_mask(weights, covariance, groups, *, k=8, exceptions=2,
                       policy='greedy', eta=0.01):
    if not isinstance(k, int) or k < 1 or not isinstance(exceptions, int) or not 0 <= exceptions <= k:
        raise ValueError('Invalid row or exception budget')
    if policy not in ('greedy', 'uniform'):
        raise ValueError('Unknown exception policy')
    pairs, costs = isolated_pair_costs(weights, covariance, groups, eta)
    m, n = weights.shape
    if m % k:
        raise ValueError('This bounded screen requires whole k-row blocks')
    keep = torch.ones((m, n), dtype=torch.bool, device=weights.device)
    free_rows = torch.zeros(m, dtype=torch.bool, device=weights.device)
    proxy, shared_proxy, independent_proxy = 0.0, 0.0, float(costs.min(-1).values.sum())
    for start in range(0, m, k):
        c = costs[start:start+k]
        independent = c.min(-1).values.sum(-1)
        shared_proxy += float(c.sum(0).min(-1).values.sum())
        active = torch.ones(k, dtype=torch.bool, device=weights.device)
        chosen = []
        for _ in range(exceptions):
            available = active.nonzero().flatten()
            if policy == 'uniform':
                row = int(available[0])
            else:
                totals = c[active].sum(0)
                objective = (totals[None] - c[available]).min(-1).values.sum(-1) + independent[available]
                row = int(available[objective.argmin()])
            chosen.append(row)
            active[row] = False
        choices = c.argmin(-1)
        if active.any():
            choices[active] = c[active].sum(0).argmin(-1)
        if len(pairs):
            losers = pairs[None].expand(k, -1, -1).gather(-1, (1-choices)[..., None]).squeeze(-1)
            keep[start:start+k].scatter_(1, losers, False)
            proxy += float(c.gather(-1, choices[..., None]).sum())
        if chosen:
            free_rows[start + torch.tensor(chosen, device=weights.device)] = True
    assert torch.all(keep.sum(1) == len(groups))
    bits_per_pair_block = exceptions + int(exceptions < k)
    # Exception row identities are once per row block, not per pair.
    row_map_bits = (m // k) * math.ceil(math.log2(math.comb(k, exceptions)))
    return keep, free_rows, {
        'k': k, 'exceptions_per_block': exceptions, 'policy': policy,
        'isolated_pair_proxy': proxy, 'strict_shared_proxy': shared_proxy,
        'independent_proxy': independent_proxy,
        'selector_bits': (m // k) * len(pairs) * bits_per_pair_block,
        'independent_selector_bits': m * len(pairs),
        'exception_identity_bits_lower_bound': row_map_bits,
        'logical_selector_count_ratio': bits_per_pair_block / k,
        'area_ratio_measured': False,
        'mapping_requirement': 'Static within-block output placement/scatter; costs not yet measured',
    }
