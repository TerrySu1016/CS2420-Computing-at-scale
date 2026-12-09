"""Hardware-restricted shared power-of-two pair slopes; experimental only."""
import torch
from ccpack.collision_codes import PAIRS, pairings

EXPONENTS = (-2, -1, 0, 1, 2)


def basis(exponents, dtype=torch.float32):
    scales = torch.pow(2., exponents.to(dtype))
    directions = torch.zeros((*scales.shape, 4, 2), device=scales.device, dtype=dtype)
    directions[..., 0, 0] = 1
    directions[..., 1, 1] = 1
    directions[..., 2:, 0] = 1
    directions[..., 2, 1] = scales
    directions[..., 3, 1] = -scales
    normals = torch.stack((directions[..., 1], -directions[..., 0]), dim=-1)
    return directions, normals


@torch.no_grad()
def choose_shift_codes(weights, covariance, mode='joint', fixed_pairs=None, eta=.01, macro_batch=4):
    if mode not in ('rms', 'fixed', 'joint'):
        raise ValueError('Unknown strategy')
    w, h = weights.float(), covariance.float()
    if w.shape[1] % 8 or h.shape != (w.shape[1],)*2:
        raise ValueError('Invalid shapes')
    if mode == 'fixed' and (fixed_pairs is None or fixed_pairs.shape != (w.shape[1]//2, 2)):
        raise ValueError('Fixed-pair control requires its pair permutation')
    a = h.clone()
    a.diagonal().add_(eta*h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    exps = torch.tensor(EXPONENTS, device=w.device)
    _, normals = basis(exps)
    pair_bank = torch.tensor(PAIRS, device=w.device)
    lookup = {p: i for i, p in enumerate(PAIRS)}
    matching = torch.tensor([[lookup[p] for p in m] for m in pairings()], device=w.device)
    output_pairs, output_codes, output_exps, total = [], [], [], 0.
    for start in range(0, w.shape[1]//8, macro_batch):
        stop = min(start+macro_batch, w.shape[1]//8)
        b = stop-start
        idx = 8*torch.arange(start, stop, device=w.device)[:, None, None] + pair_bank
        c = inverse[idx[..., :, None], idx[..., None, :]]
        denominator = torch.einsum('eki,bpij,ekj->bpek', normals, c, normals)
        local = w[:, idx].permute(1, 0, 2, 3)
        violation = torch.einsum('brpi,eki->brpek', local, normals)
        costs = violation.square()/denominator[:, None]
        minimum, codes = costs.min(-1)
        scores = minimum.sum(1)
        if mode == 'rms':
            diagonal = h.diag()
            ratio = .5*torch.log2(diagonal[idx[..., 0]].clamp_min(1e-20)
                                  /diagonal[idx[..., 1]].clamp_min(1e-20))
            exponent_ids = (ratio[..., None]-exps).abs().argmin(-1)
            score = scores.gather(-1, exponent_ids[..., None]).squeeze(-1)
        else:
            score, exponent_ids = scores.min(-1)
        if mode == 'fixed':
            local_pairs = fixed_pairs.reshape(-1, 4, 2)[start:stop] - 8*torch.arange(start, stop, device=w.device)[:, None, None]
            if not torch.equal(local_pairs.reshape(-1, 8).sort(-1).values,
                               torch.arange(8, device=w.device).expand(b, -1)):
                raise ValueError('Fixed pairs cross a macro boundary')
            pair_ids = torch.tensor([[lookup[tuple(p)] for p in macro] for macro in local_pairs.tolist()], device=w.device)
        else:
            chosen = score[:, matching].sum(-1).argmin(-1)
            pair_ids = matching[chosen]
        selected_codes = codes.gather(-1, exponent_ids[:, None, :, None].expand(-1, len(w), -1, 1)).squeeze(-1)
        batch = torch.arange(b, device=w.device)
        output_pairs.append(idx[batch[:, None], pair_ids].reshape(-1, 2))
        output_codes.append(selected_codes.gather(2, pair_ids[:, None].expand(-1, len(w), -1)).permute(1, 0, 2).reshape(len(w), -1))
        output_exps.append(exps[exponent_ids[batch[:, None], pair_ids]].reshape(-1))
        total += float(score[batch[:, None], pair_ids].sum())
    exponent = torch.cat(output_exps)
    return torch.cat(output_pairs), torch.cat(output_codes, 1), exponent, {
        'mode': mode, 'proxy_cost_sum': total,
        'exponent_histogram': {str(e): int((exponent == e).sum()) for e in EXPONENTS},
        'additional_shared_exponent_bits_per_pair': 3,
        'additional_shared_fp16_scale_units_per_eight': 4,
        'shared_preadds_per_eight': 8, 'same_coefficient_and_row_selector_counts': True,
        'equal_physical_cost_to_original': False}


@torch.no_grad()
def fit_shift_codes(weights, covariance, pairs, codes, exponents, eta=.01, batch_rows=4):
    w, h = weights.float(), covariance.float()
    p = w.shape[1]//2
    if (pairs.shape != (p, 2) or codes.shape != (len(w), p) or exponents.shape != (p,)
            or not torch.equal(pairs.flatten().sort().values, torch.arange(2*p, device=w.device))
            or not torch.isin(exponents, torch.tensor(EXPONENTS, device=w.device)).all()
            or codes.min() < 0 or codes.max() > 3):
        raise ValueError('Invalid shared-shift format')
    order = pairs.flatten()
    a = h[order][:, order].clone()
    a.diagonal().add_(eta*h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    pair_inverse = inverse.reshape(p, 2, p, 2)
    direction_table, normal_table = basis(exponents)
    cols = torch.arange(p, device=w.device)[None]
    directions, normals = direction_table[cols, codes], normal_table[cols, codes]
    original = w[:, order]
    coefficients = torch.empty_like(codes, dtype=w.dtype)
    max_residual = 0.
    for start in range(0, len(w), batch_rows):
        stop = min(start+batch_rows, len(w))
        q = normals[start:stop]
        gram = torch.einsum('bpi,piqj,bqj->bpq', q, pair_inverse, q)
        rhs = (original[start:stop].reshape(-1, p, 2)*q).sum(-1).unsqueeze(-1)
        z = torch.cholesky_solve(rhs, torch.linalg.cholesky(gram))
        delta = (z*q).reshape(stop-start, -1) @ inverse
        fitted = (original[start:stop]-delta).reshape(stop-start, p, 2)
        d = directions[start:stop]
        coefficients[start:stop] = (fitted*d).sum(-1)/d.square().sum(-1)
        max_residual = max(max_residual, float((gram @ z-rhs).norm()/rhs.norm().clamp_min(1e-20)))
    coefficients = coefficients.to(weights.dtype)
    effective = torch.empty_like(weights)
    effective[:, order] = (coefficients[..., None]*directions.to(weights.dtype)).reshape(len(w), -1)
    if not torch.isfinite(effective).all():
        raise FloatingPointError('Nonfinite endpoint')
    return {'weight': effective, 'coefficients': coefficients, 'pairs': pairs,
            'codes': codes, 'exponents': exponents}, {'max_solve_relative_residual': max_residual}


@torch.no_grad()
def shift_forward(inputs, endpoint, round_intermediates=True):
    x = inputs[:, endpoint['pairs']].float()
    scales = torch.pow(2., endpoint['exponents'].float())
    shifted = x[..., 1]*scales
    dtype = endpoint['coefficients'].dtype
    if round_intermediates:
        shifted = shifted.to(dtype).float()
    features = torch.stack((x[..., 0], x[..., 1], x[..., 0]+shifted, x[..., 0]-shifted), -1)
    if round_intermediates:
        features = features.to(dtype)
    if not torch.isfinite(features).all():
        raise FloatingPointError('Shared scale/pre-add overflow')
    table = torch.zeros((*endpoint['coefficients'].shape, 4), device=x.device, dtype=dtype)
    table.scatter_(-1, endpoint['codes'].unsqueeze(-1), endpoint['coefficients'].unsqueeze(-1))
    return features.reshape(len(x), -1).float() @ table.reshape(len(table), -1).float().T
