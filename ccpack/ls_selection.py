"""Greedy pair-support search using exact conditional anchored-LS costs.

Groups and their singleton/pair status are fixed. Each proposal exchanges the
survivor of ONE pair, refitting all retained coefficients of the output row.
This is bounded coordinate search, not a global support optimum or a novelty
claim. Inverse/Schur identities are standard constrained least squares.
"""
import torch


def _constraint_state(c, w, removed):
    matrix = c[removed[:, :, None], removed[:, None, :]]
    q = torch.cholesky_inverse(torch.linalg.cholesky(matrix))
    target = w.gather(1, removed)
    z = torch.bmm(q, target.unsqueeze(-1)).squeeze(-1)
    loss = (target * z).sum(1)
    return q, z, loss


def _replacement(c, w, removed, q, z, position, incoming):
    """Exact loss change and inverse update for replacing one zero constraint."""
    batch = torch.arange(len(w), device=w.device)
    column = q[batch, :, position]
    diagonal = column[batch, position]
    cross = c[incoming[:, None], removed]
    s = torch.bmm(q, cross.unsqueeze(-1)).squeeze(-1)
    sj = s[batch, position]
    zj = z[batch, position]
    denominator = c[incoming, incoming] - (cross * s).sum(1) + sj.square() / diagonal
    residual = w[batch, incoming] - (cross * z).sum(1) + sj * zj / diagonal
    if not torch.all(denominator > 0):
        raise FloatingPointError('Nonpositive conditional variance in support swap')
    change = residual.square() / denominator - zj.square() / diagonal
    vector = s - column * (sj / diagonal)[:, None]
    vector[batch, position] = -1
    return change, column, diagonal, vector, denominator, residual


def _apply(q, z, position, proposal):
    _, column, diagonal, vector, denominator, residual = proposal
    batch = torch.arange(len(q), device=q.device)
    zj = z[batch, position]
    new_q = q - column[:, :, None] * column[:, None, :] / diagonal[:, None, None]
    new_q += vector[:, :, None] * vector[:, None, :] / denominator[:, None, None]
    new_z = z - column * (zj / diagonal)[:, None] - vector * (residual / denominator)[:, None]
    return new_q, new_z


@torch.no_grad()
def select_with_ls(weights, covariance, groups, initial_keep, *, eta=.01,
                   proposals_per_row=64, passes=1, batch_rows=8,
                   relative_improvement=1e-6):
    """Return selected mask and audit; final coefficients use the usual LS solver.

    The shortlist uses a cheaper *fixed-other-coefficients* swap loss. Acceptance
    uses the exact reoptimized whole-row anchored objective. Shortlists are
    refreshed at each pass, but not between individual proposals within a pass.
    A fresh factorization audits each completed pass; numerical regressions are
    rolled back per row and recorded. No evaluation data enters this routine.
    """
    if eta <= 0 or proposals_per_row < 0 or passes < 0 or batch_rows < 1:
        raise ValueError('Invalid search settings')
    dtype = torch.float64 if weights.dtype == torch.float64 else torch.float32
    w, h = weights.to(dtype), covariance.to(dtype)
    m, n = w.shape
    flat = [i for group in groups for i in group]
    if sorted(flat) != list(range(n)) or any(len(g) not in (1, 2) for g in groups):
        raise ValueError('Expected a complete singleton/pair partition')
    if h.shape != (n, n) or initial_keep.shape != w.shape or initial_keep.dtype != torch.bool:
        raise ValueError('Invalid covariance or mask')
    pairs = torch.tensor([g for g in groups if len(g) == 2], device=w.device, dtype=torch.long).reshape(-1, 2)
    singletons = [g[0] for g in groups if len(g) == 1]
    if not torch.all(initial_keep[:, pairs].sum(-1) == 1) or not torch.all(initial_keep[:, singletons]):
        raise ValueError('Mask violates fixed groups')
    if not len(pairs):
        return initial_keep.clone(), {'pair_count': 0, 'accepted_swaps': 0, 'changed_choices': 0}
    damping = eta * h.diag().mean()
    if damping <= 0:
        raise ValueError('Nonpositive covariance scale')
    a = h.clone()
    a.diagonal().add_(damping)
    c = torch.cholesky_inverse(torch.linalg.cholesky(a))
    partner_sum = pairs.sum(1)
    keep = initial_keep.clone()
    loss_before, loss_after, changed_by_row = [], [], []
    accepted_total = attempted_total = rollback_total = 0
    actual_cap = min(proposals_per_row, len(pairs))
    for start in range(0, m, batch_rows):
        end = min(start + batch_rows, m)
        wb = w[start:end]
        batch = torch.arange(end-start, device=w.device)
        removed = pairs[None].expand(end-start, -1, -1).gather(
            2, (~keep[start:end, pairs]).long().argmax(2, keepdim=True)).squeeze(2)
        original_removed = removed.clone()
        q, z, loss = _constraint_state(c, wb, removed)
        initial_loss = loss.clone()
        for _ in range(passes):
            prior_removed, prior_loss = removed.clone(), loss.clone()
            # Current optimal weights and gradient for ranking only.
            delta = -torch.bmm(z[:, None, :], c[removed]).squeeze(1)
            recovered = wb + delta
            recovered.scatter_(1, removed, 0.)
            gradient = delta @ a
            survivors = partner_sum[None] - removed
            value = recovered.gather(1, survivors)
            ga = gradient.gather(1, removed)
            shortlist_cost = value.square() * a[survivors, survivors]
            shortlist_cost -= (value * a[removed, survivors] - ga).square() / a[removed, removed]
            order = torch.argsort(shortlist_cost, dim=1, stable=True)[:, :actual_cap]
            for step in range(actual_cap):
                position = order[:, step]
                incoming = partner_sum[position] - removed[batch, position]
                proposal = _replacement(c, wb, removed, q, z, position, incoming)
                change = proposal[0]
                accept = change < -relative_improvement * loss.clamp_min(torch.finfo(dtype).tiny)
                next_q, next_z = _apply(q, z, position, proposal)
                q = torch.where(accept[:, None, None], next_q, q)
                z = torch.where(accept[:, None], next_z, z)
                removed[batch, position] = torch.where(accept, incoming, removed[batch, position])
                loss += torch.where(accept, change, 0.)
                accepted_total += int(accept.sum())
                attempted_total += len(wb)
            # Independent fresh factorization removes accumulated update drift.
            q, z, loss = _constraint_state(c, wb, removed)
            rollback = loss > prior_loss
            rollback_total += int(rollback.sum())
            if rollback.any():
                removed[rollback] = prior_removed[rollback]
                q, z, loss = _constraint_state(c, wb, removed)
        keep[start:end] = True
        keep[start:end].scatter_(1, removed, False)
        loss_before.extend(initial_loss.cpu().tolist())
        loss_after.extend(loss.cpu().tolist())
        changed_by_row.extend((removed != original_removed).sum(1).cpu().tolist())
    assert torch.all(keep[:, pairs].sum(-1) == 1)
    assert torch.all(keep.sum(1) == initial_keep.sum(1))
    return keep, {
        'method': 'bounded exact conditional-LS survivor swaps; fixed groups',
        'shortlist': 'fixed-other-coefficients loss, refreshed once per pass',
        'eta': eta, 'damping': float(damping), 'passes': passes,
        'proposals_per_row_per_pass': actual_cap, 'batch_rows': batch_rows,
        'pair_count': len(pairs), 'attempted_swaps': attempted_total,
        'accepted_swaps': accepted_total, 'numerical_rollback_rows': rollback_total,
        'changed_choices': sum(changed_by_row), 'changed_choices_per_row': changed_by_row,
        'anchored_objective_before': sum(loss_before), 'anchored_objective_after': sum(loss_after),
        'per_row_objective_before': loss_before, 'per_row_objective_after': loss_after,
        'global_optimum_claimed': False,
    }
