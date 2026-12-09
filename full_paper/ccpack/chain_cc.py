"""One-deletion blocks mapped to overlapping two-input CC lanes.

This is an execution interpretation of established (M-1):M sparsity, not a
new generic sparse format. The experiment compares it to partitioned 1:2 CC.
"""
import torch
from ccpack.dual_ls import row_ls_dual


def nested_four_blocks(groups, n, device):
    pairs = [g for g in groups if len(g) == 2]
    singles = [g[0] for g in groups if len(g) == 1]
    if len(pairs)*4 != n or len(singles) != 2*len(pairs):
        raise ValueError('Expected exactly 75% retained columns')
    blocks = [[pair[0], singles[2*i], singles[2*i+1], pair[1]] for i, pair in enumerate(pairs)]
    if sorted(j for b in blocks for j in b) != list(range(n)):
        raise ValueError('Blocks must partition original columns')
    return torch.tensor(blocks, dtype=torch.long, device=device)


def check_blocks(blocks, n):
    if blocks.ndim != 2 or blocks.shape[1] < 2 or sorted(blocks.flatten().tolist()) != list(range(n)):
        raise ValueError('Invalid input partition')


def chain_indices(blocks, removed_position):
    """Lane p selects block[p] or block[p+1], according to p >= deletion."""
    m, g = removed_position.shape
    width = blocks.shape[1]
    if g != len(blocks) or torch.any(removed_position < 0) or torch.any(removed_position >= width):
        raise ValueError('Invalid deletion positions')
    lane = torch.arange(width-1, device=blocks.device)[None, None, :]
    position = lane + (lane >= removed_position[..., None]).long()
    return blocks[None].expand(m, -1, -1).gather(-1, position)


def packed_chain_reference(weight, keep, blocks, inputs):
    """Reference gather/MAC execution in original coordinates; no fast kernel."""
    check_blocks(blocks, weight.shape[1])
    if not torch.all((~keep[:, blocks]).sum(-1) == 1):
        raise ValueError('Exactly one dropped coordinate per block required')
    deleted = (~keep[:, blocks]).long().argmax(-1)
    selected = chain_indices(blocks, deleted)
    values = weight.gather(1, selected.flatten(1)).reshape(selected.shape)
    return (inputs[:, selected] * values[None]).sum((-1, -2))


@torch.no_grad()
def drop_one_ls(weights, covariance, blocks, *, fits=2, eta=0.01):
    if fits not in (1, 2):
        raise ValueError('One or two fits only')
    w, h = weights.float(), covariance.float()
    check_blocks(blocks, w.shape[1])
    a = h.clone()
    a.diagonal().add_(eta*h.diag().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    score = w[:, blocks].square()/inverse.diag()[blocks]
    drop = score.argmin(-1)
    expanded = blocks[None].expand(len(w), -1, -1)
    removed = expanded.gather(-1, drop[..., None]).squeeze(-1)
    keep = torch.ones_like(w, dtype=torch.bool).scatter_(1, removed, False)
    before, diag_before = row_ls_dual(w, h, keep, eta=eta, return_diagnostics=True)
    delta = before-w
    loss_before = ((delta@a)*delta).sum(1)
    audit = {'fits': fits, 'first_fit': diag_before, 'anchored_before': float(loss_before.sum()),
             'global_optimum_claimed': False}
    if fits == 1:
        return before.to(weights.dtype), keep, audit
    gradient_removed = (delta@a).gather(1, removed)
    candidate_value = before[:, blocks]
    ars = a[removed[..., None], blocks[None]]
    cost = candidate_value.square()*a.diag()[blocks] - (
        candidate_value*ars-gradient_removed[..., None]).square()/a.diag()[removed][..., None]
    cost.scatter_(-1, drop[..., None], float('inf'))
    best_cost, best_drop = cost.min(-1)
    proposal_drop = torch.where(best_cost < 0, best_drop, drop)
    proposal_removed = expanded.gather(-1, proposal_drop[..., None]).squeeze(-1)
    proposal = torch.ones_like(keep).scatter_(1, proposal_removed, False)
    after, diag_after = row_ls_dual(w, h, proposal, eta=eta, return_diagnostics=True)
    delta_after = after-w
    loss_after = ((delta_after@a)*delta_after).sum(1)
    accept = loss_after < loss_before*(1-1e-6)
    final_keep = torch.where(accept[:, None], proposal, keep)
    fitted = torch.where(accept[:, None], after, before).to(weights.dtype)
    audit.update(second_fit=diag_after, accepted_rows=int(accept.sum()),
                 changed_choices=int((final_keep != keep).sum())//2,
                 anchored_after=float(torch.where(accept, loss_after, loss_before).sum()))
    if not torch.isfinite(fitted).all() or not torch.all(fitted[~final_keep] == 0):
        raise FloatingPointError('Invalid fitted chain weights')
    return fitted, final_keep, audit
