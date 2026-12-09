"""Conventional partial pair CC and exact fixed-mask anchored LS utilities.

These are reference constructions and linear algebra identities, not new algorithms.
"""
import torch


@torch.no_grad()
def partial_pair_mask(score, removed_columns):
    """Merge selected contiguous pairs; unmerged inputs are singleton groups."""
    rows, width = score.shape
    if width % 2 or not 0 <= removed_columns <= width // 2:
        raise ValueError('Partial pair CC needs an even width and at most 50% removal')
    paired = score.square().reshape(rows, -1, 2)
    penalty = paired.min(-1).values.sum(0)
    merged = torch.argsort(penalty, stable=True)[:removed_columns].sort().values
    keep = torch.ones_like(score, dtype=torch.bool)
    choices = paired[:, merged].argmax(-1)
    deleted = 2 * merged[None, :] + 1 - choices
    keep.scatter_(1, deleted, False)
    groups = []
    merged_set = set(merged.cpu().tolist())
    for pair in range(width // 2):
        if pair in merged_set:
            groups.append([2 * pair, 2 * pair + 1])
        else:
            groups.extend([[2 * pair], [2 * pair + 1]])
    assert len(groups) == width - removed_columns
    return keep, groups


@torch.no_grad()
def anchored_inverse(covariance, eta=.01):
    h = covariance.float().clone()
    damping = eta * h.diag().mean()
    if not torch.isfinite(h).all() or damping <= 0:
        raise ValueError('Covariance needs finite values and positive mean variance')
    h.diagonal().add_(damping)
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(h))
    return (inverse + inverse.T) * .5


@torch.no_grad()
def deleted_support_ls(weights, inverse, keep, batch_rows=8):
    """Exact anchored LS via deleted support: q=w-w_D (G_DD)^-1 G_D,:.

    G is the inverse of H + lambda I. Algebraically identical to the usual
    retained-support solve, advantageous when relatively few entries are deleted.
    """
    w = weights.float()
    if w.shape != keep.shape or inverse.shape != (w.shape[1],) * 2:
        raise ValueError('Incompatible shapes')
    counts = (~keep).sum(1)
    if not torch.all(counts == counts[0]):
        raise ValueError('Rows must delete the same number of entries')
    if counts[0] == 0:
        return weights.clone()
    deleted = (~keep).nonzero()[:, 1].reshape(w.shape[0], int(counts[0]))
    result = w.clone()
    for start in range(0, w.shape[0], batch_rows):
        end = min(start + batch_rows, w.shape[0])
        d = deleted[start:end]
        a = inverse[d[:, :, None], d[:, None, :]]
        rhs = w[start:end].gather(1, d)
        solution = torch.cholesky_solve(rhs.unsqueeze(-1), torch.linalg.cholesky(a))
        correction = torch.bmm(solution.transpose(1, 2), inverse[d]).squeeze(1)
        result[start:end] -= correction
    result[~keep] = 0
    return result.to(weights.dtype)


@torch.no_grad()
def selector_reference(weights, keep, groups, inputs):
    """Return explicit packed-reference output and max nonzeros per physical slot."""
    width = weights.shape[1]
    flattened = [index for group in groups for index in group]
    if sorted(flattened) != list(range(width)):
        raise ValueError('Groups must partition all logical input columns')
    padded = [group + [group[0]] * (2 - len(group)) for group in groups]
    indices = torch.tensor(padded, device=weights.device)
    valid = torch.tensor([[True, len(group) == 2] for group in groups], device=weights.device)
    support = keep[:, indices] & valid[None, :, :]
    if not torch.all(support.sum(-1) == 1):
        raise ValueError('Every row must have one retained input per physical column')
    selected = indices[None, :, :].expand(weights.shape[0], -1, -1).gather(
        2, support.long().argmax(-1, keepdim=True)).squeeze(-1)
    packed = weights.gather(1, selected)
    out = torch.stack([(inputs[t, selected] * packed).sum(-1) for t in range(len(inputs))])
    return out, int(support.sum(-1).max())
