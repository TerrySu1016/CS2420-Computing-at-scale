"""Fixed-budget direction recoding with joint within-eight constraint costs.

Coordinate descent and Hessian projection are known techniques. This is an
experimental algorithm component, not an established novelty claim.
"""
import torch
from ccpack.collision_codes import NORMALS


def joint_macro_cost(weight, inverse, codes):
    """Cost of all four pair constraints jointly, outside coordinates free."""
    q = torch.tensor(NORMALS, device=weight.device, dtype=weight.dtype)[codes]
    c = inverse.reshape(-1, 4, 2, 4, 2)
    gram = torch.einsum('bpi,bpiqj,bqj->bpq', q, c, q)
    rhs = (weight.reshape(-1, 4, 2) * q).sum(-1)
    solution = torch.linalg.solve(gram, rhs.unsqueeze(-1)).squeeze(-1)
    return (rhs * solution).sum(-1)


@torch.no_grad()
def refine_codes(weights, covariance, pairs, codes, *, sweeps=2, macro_batch=8, eta=.01):
    if sweeps < 1 or sweeps > 2 or macro_batch < 1:
        raise ValueError('Only the declared one/two bounded sweeps are supported')
    w = weights.float()
    n = w.shape[1]
    if n % 8 or codes.shape != (len(w), n//2) or pairs.shape != (n//2, 2):
        raise ValueError('Invalid pair/code shape')
    order = pairs.flatten()
    expected = torch.arange(n, device=w.device).reshape(-1, 8)
    if not torch.equal(order.reshape(-1, 8).sort(-1).values, expected):
        raise ValueError('Pairings must stay within contiguous eight-input macros')
    if codes.min() < 0 or codes.max() > 3:
        raise ValueError('Invalid direction code')
    h = covariance.float().clone()
    h.diagonal().add_(eta * h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(h))
    selected = codes.clone()
    initial_total, final_total, changed = 0., 0., 0
    for start in range(0, n//8, macro_batch):
        stop = min(n//8, start+macro_batch)
        ids = order.reshape(-1, 8)[start:stop]
        b = len(ids)
        local_w = w[:, ids].reshape(-1, 8)
        local_c = inverse[ids[:, :, None], ids[:, None, :]]
        local_c = local_c[None].expand(len(w), -1, -1, -1).reshape(-1, 8, 8)
        current = codes.reshape(len(w), -1, 4)[:, start:stop].reshape(-1, 4).clone()
        initial = joint_macro_cost(local_w, local_c, current)
        best_cost = initial
        for _ in range(sweeps):
            for position in range(4):
                choices = current[:, None].expand(-1, 4, -1).clone()
                choices[:, :, position] = torch.arange(4, device=w.device)
                costs = joint_macro_cost(local_w[:, None].expand(-1, 4, -1).reshape(-1, 8),
                    local_c[:, None].expand(-1, 4, -1, -1).reshape(-1, 8, 8),
                    choices.reshape(-1, 4)).reshape(-1, 4)
                new_cost, choice = costs.min(-1)
                improve = new_cost < best_cost - 1e-7 * best_cost.abs().clamp_min(1e-12)
                current[improve, position] = choice[improve]
                best_cost = torch.where(improve, new_cost, best_cost)
        final = joint_macro_cost(local_w, local_c, current)
        if not torch.isfinite(final).all() or torch.any(final > initial + 1e-4*initial.abs().clamp_min(1e-10)):
            raise FloatingPointError('Local coordinate objective increased')
        selected.reshape(len(w), -1, 4)[:, start:stop] = current.reshape(len(w), b, 4)
        changed += int((current != codes.reshape(len(w), -1, 4)[:, start:stop].reshape(-1, 4)).sum())
        initial_total += float(initial.sum())
        final_total += float(final.sum())
    return selected, {'sweeps': sweeps, 'initial_joint_proxy': initial_total,
        'final_joint_proxy': final_total, 'changed_codes': changed,
        'inference_format_changed': False,
        'objective_scope': 'within-eight joint constraints; cross-macro interactions remain approximated'}
