"""One-shot pair direction coding, an exploratory CC extension.

Shape/gain coding, LUT arithmetic and constrained LS are established ideas.
The fixed four-direction dictionary is NOT claimed as a new quantizer.
"""
import itertools

import torch


PAIRS = tuple(itertools.combinations(range(8), 2))
# A coefficient times a direction; the corresponding perpendicular normal
# imposes one homogeneous linear constraint on the two effective weights.
DIRECTIONS = ((1., 0.), (0., 1.), (1., 1.), (1., -1.))
NORMALS = ((0., 1.), (1., 0.), (1., -1.), (1., 1.))


def pairings(items=tuple(range(8))):
    if not items:
        return [()]
    a, *tail = items
    result = []
    for b in tail:
        rest = tuple(i for i in tail if i != b)
        result.extend((((a, b),) + p) for p in pairings(rest))
    return result


@torch.no_grad()
def choose_codes(weights, covariance, direction_count=4, eta=.01, macro_batch=16):
    """Choose minimum-cost perfect pairings and per-row directions offline.

    Each proposed pair uses exact isolated linear-constraint OBS cost. The
    sum is a proxy, not the jointly constrained objective. Search all 105
    perfect pairings within each contiguous eight-input macro.
    """
    w, h = weights.float(), covariance.float()
    if w.shape[1] % 8 or direction_count not in (2, 4) or h.shape != (w.shape[1],) * 2:
        raise ValueError('Invalid shape or codebook')
    a = h.clone()
    a.diagonal().add_(eta * h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    normals = torch.tensor(NORMALS[:direction_count], device=w.device)
    candidates = torch.tensor(PAIRS, device=w.device)
    lookup = {pair: i for i, pair in enumerate(PAIRS)}
    matching_table = torch.tensor([[lookup[p] for p in matching] for matching in pairings()], device=w.device)
    final_pairs, final_codes = [], []
    proxy = 0.
    for start in range(0, w.shape[1] // 8, macro_batch):
        end = min(start + macro_batch, w.shape[1] // 8)
        idx = 8 * torch.arange(start, end, device=w.device)[:, None, None] + candidates
        sub = inverse[idx[..., :, None], idx[..., None, :]]
        denominator = torch.einsum('ci,bpij,cj->bpc', normals, sub, normals)
        local = w[:, idx].permute(1, 0, 2, 3)
        rhs = torch.einsum('brpi,ci->brpc', local, normals)
        cost = rhs.square() / denominator[:, None]
        minimum, choices = cost.min(-1)
        pair_score = minimum.sum(1)
        match_score = pair_score[:, matching_table].sum(-1)
        chosen_match = match_score.argmin(-1)
        pair_ids = matching_table[chosen_match]
        batch_ids = torch.arange(end-start, device=w.device)
        final_pairs.append(idx[batch_ids[:, None], pair_ids].reshape(-1, 2))
        codes = choices.gather(2, pair_ids[:, None].expand(-1, len(w), -1))
        final_codes.append(codes.permute(1, 0, 2).reshape(len(w), -1))
        proxy += float(match_score[batch_ids, chosen_match].sum())
    return torch.cat(final_pairs), torch.cat(final_codes, dim=1), {'proxy_cost_sum': proxy}


@torch.no_grad()
def fit_codes(weights, covariance, pairs, codes, eta=.01, batch_rows=4):
    """Exact anchored LS with one direction constraint per pair and row.

    Solve Q C Q^T z = Q w, then w_tilde = w - C Q^T z. This generalizes
    standard fixed-support LS to linear equality constraints; not a new LS
    identity. Store one FP16/FP32 coefficient per pair, not two free weights.
    """
    w, h = weights.float(), covariance.float()
    order = pairs.flatten().to(w.device)
    if (codes.shape != (len(w), w.shape[1] // 2) or pairs.shape != (w.shape[1] // 2, 2)
            or not torch.equal(order.sort().values, torch.arange(w.shape[1], device=w.device))
            or codes.min() < 0 or codes.max() >= len(DIRECTIONS)):
        raise ValueError('Invalid pair permutation or code dimensions')
    a = h[order][:, order].clone()
    a.diagonal().add_(eta * h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    pair_inverse = inverse.reshape(len(pairs), 2, len(pairs), 2)
    original = w[:, order]
    normals = torch.tensor(NORMALS, device=w.device)[codes]
    directions = torch.tensor(DIRECTIONS, device=w.device)[codes]
    coefficients = torch.empty_like(codes, dtype=w.dtype)
    max_residual = 0.
    for start in range(0, len(w), batch_rows):
        end = min(start + batch_rows, len(w))
        q = normals[start:end]
        sub = torch.einsum('bpi,piqj,bqj->bpq', q, pair_inverse, q)
        rhs = (original[start:end].reshape(-1, len(pairs), 2) * q).sum(-1).unsqueeze(-1)
        z = torch.cholesky_solve(rhs, torch.linalg.cholesky(sub))
        delta = (z * q).reshape(end-start, -1) @ inverse
        fitted = (original[start:end] - delta).reshape(end-start, len(pairs), 2)
        d = directions[start:end]
        coefficients[start:end] = (fitted*d).sum(-1) / d.square().sum(-1)
        residual = (sub @ z - rhs).norm() / rhs.norm().clamp_min(1e-20)
        max_residual = max(max_residual, float(residual))
    coefficients = coefficients.to(weights.dtype)
    expanded = coefficients[:, :, None] * directions.to(weights.dtype)
    effective = torch.empty_like(weights)
    effective[:, order] = expanded.reshape(len(w), -1)
    if not torch.isfinite(effective).all():
        raise FloatingPointError('Non-finite coded endpoint')
    gradient = (effective.float()-w) @ (h + eta * h.diag().mean() * torch.eye(h.shape[0], device=h.device))
    tangent = (gradient[:, order].reshape(len(w), len(pairs), 2) * directions).sum(-1)
    return effective, coefficients, {'max_solve_relative_residual': max_residual,
        'post_cast_tangent_gradient_norm': float(tangent.norm()),
        'sum_difference_fraction': float((codes >= 2).float().mean()),
        'precision': 'FP32 constrained solve; coefficient cast to source weight dtype'}


@torch.no_grad()
def reference_forward(inputs, coefficients, pairs, codes, round_preadds=True):
    """Slow reference, not a fast GPU kernel; explicitly rounds pre-adds."""
    x = inputs[:, pairs]
    features = torch.stack((x[:, :, 0], x[:, :, 1],
                            x[:, :, 0] + x[:, :, 1], x[:, :, 0] - x[:, :, 1]), dim=-1)
    if round_preadds:
        features = features.to(coefficients.dtype)
    table = torch.zeros((len(coefficients), len(pairs), 4), device=coefficients.device,
                        dtype=coefficients.dtype)
    table.scatter_(-1, codes.unsqueeze(-1), coefficients.unsqueeze(-1))
    return features.reshape(len(inputs), -1).float() @ table.reshape(len(coefficients), -1).float().T
