"""Matched one-deletion N:M assignment experiments, not a novelty claim.

For a group g the additive deletion surrogate is sum_r min_j_in_g S[r,j].
A coordinate assignment minimizes this objective exactly for one slot. This
is the RIA/Pool--Yu family of permutation searches, specialized to (M-1):M.
The OBS score is only a singleton approximation to joint reconstruction loss.
"""
import torch
from scipy.optimize import linear_sum_assignment

METHODS = ('nm_wanda_lsa_ls', 'nm_ria_lsa_ls',
           'nm_obs_lsa_ls', 'nm_obs_tile128_lsa_ls')
CONTROLS = METHODS[:2]
CANDIDATES = METHODS[2:]


@torch.no_grad()
def assignment_cost(fixed, movable, batch=8):
    """Rows are fixed groups, columns are movable inputs; cost is deleted sum."""
    if fixed.ndim != 2 or movable.ndim != 2 or fixed.shape[0] != movable.shape[0]:
        raise ValueError('Expected common output-row dimension')
    a, b = fixed.T.contiguous(), movable.T.contiguous()
    matrix = torch.empty((len(a), len(b)), device=a.device, dtype=a.dtype)
    for start in range(0, len(a), batch):
        matrix[start:start+batch] = torch.minimum(a[start:start+batch, None], b[None]).sum(-1)
    return matrix


@torch.no_grad()
def assign_groups(score, width=4, band=None):
    rows, inputs = score.shape
    band = inputs if band is None else band
    if inputs % band or band % width or width < 2:
        raise ValueError('Input bands must contain complete groups')
    if not torch.isfinite(score).all() or (score < 0).any():
        raise ValueError('Finite nonnegative scores required')
    groups, diagnostics = [], []
    for start in range(0, inputs, band):
        s = score[:, start:start+band]
        order = s.sum(0).argsort(stable=True)
        count = band // width
        block = torch.stack([order[j*count:(j+1)*count].flip(0) if j % 2
                             else order[j*count:(j+1)*count] for j in range(width)], 1)
        objective = lambda g: float(s[:, g].min(-1).values.double().sum())
        history = [objective(block)]
        for slot in range(width):
            fixed = s[:, block[:, [j for j in range(width) if j != slot]]].min(-1).values
            movable = s[:, block[:, slot]]
            matrix = assignment_cost(fixed, movable)
            row, column = linear_sum_assignment(matrix.cpu().numpy())
            proposal = block.clone()
            proposal[:, slot] = block[torch.as_tensor(column, device=score.device), slot]
            value = objective(proposal)
            # Explicitly retain the old assignment if FP32 reduction rounding
            # makes the returned global objective worse.
            accepted = value <= history[-1]
            if accepted:
                block = proposal
            history.append(value if accepted else history[-1])
        groups.append(block + start)
        diagnostics.append({'band_start': start, 'deleted_score_history': history})
    result = torch.cat(groups)
    if not torch.equal(result.flatten().sort().values, torch.arange(inputs, device=score.device)):
        raise RuntimeError('Assignment is not a partition')
    return result, diagnostics


@torch.no_grad()
def projection_candidates(weights, covariance, methods=METHODS, width=4, batch_rows=8):
    """Reuse one dense covariance/inverse across methods; fit each support once."""
    if not methods or any(m not in METHODS for m in methods):
        raise ValueError('Unknown method')
    w, h = weights.float(), covariance.float()
    if w.shape[1] % width:
        raise ValueError('Incomplete N:M group')
    a = h.clone()
    a.diagonal().add_(0.01 * h.diag().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    obs = w.square() / inverse.diag()
    magnitude = w.abs()
    wanda = magnitude * h.diag().clamp_min(0).sqrt()
    ria = (magnitude / magnitude.sum(0).clamp_min(1e-20) +
           magnitude / magnitude.sum(1, keepdim=True).clamp_min(1e-20)) * h.diag().clamp_min(0).pow(0.25)
    for method in methods:
        score = wanda if method == METHODS[0] else ria if method == METHODS[1] else obs
        band = 128 if method == METHODS[3] else None
        blocks, search = assign_groups(score, width, band)
        removed = blocks[None].expand(len(w), -1, -1).gather(
            -1, obs[:, blocks].argmin(-1, keepdim=True)).squeeze(-1)
        keep = torch.ones_like(w, dtype=torch.bool).scatter_(1, removed, False)
        fitted = torch.empty_like(w)
        for start in range(0, len(w), batch_rows):
            rr = removed[start:start+batch_rows]
            sub = inverse[rr[:, :, None], rr[:, None, :]]
            rhs = w[start:start+batch_rows].gather(1, rr).unsqueeze(-1)
            z = torch.cholesky_solve(rhs, torch.linalg.cholesky(sub))
            delta = torch.bmm(z.transpose(1, 2), inverse[rr]).squeeze(1)
            fitted[start:start+batch_rows] = w[start:start+batch_rows] - delta
            fitted[start:start+batch_rows].scatter_(1, rr, 0.)
        fitted = fitted.to(weights.dtype)
        if not torch.isfinite(fitted).all() or not torch.all(fitted[~keep] == 0):
            raise FloatingPointError('Invalid fitted projection')
        if not torch.all(keep.sum(1) == w.shape[1] - w.shape[1] // width):
            raise RuntimeError('Support budget changed')
        delta = fitted.float() - w
        span = blocks.max(1).values - blocks.min(1).values
        detail = {'method': method, 'fits': 1, 'width': width, 'retained_per_row': int(keep[0].sum()),
            'support_selection': 'minimum singleton OBS in each group, identical across methods',
            'candidate_blocks': blocks.tolist(), 'assignment': search,
            'calibration_nmse': float(((delta @ h) * delta).sum() / ((w @ h) * w).sum().clamp_min(1e-20)),
            'original_index_span_mean_proxy': float(span.float().mean()),
            'original_index_span_max_proxy': int(span.max()),
            'span_is_physical_cost': False, 'precision': 'FP32 solve; cast to original dtype'}
        yield method, fitted, keep, detail
