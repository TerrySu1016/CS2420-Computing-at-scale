"""Residual-conditioned shared pair routing at an unchanged inference format.

Bounded block-coordinate search is established optimization, not a novelty
claim. This candidate couples row-shared routing to the full layer residual.
"""
import torch

from ccpack.collision_codes import DIRECTIONS, NORMALS, PAIRS, pairings, fit_codes


def fit_macro(target, metric, pairs, codes):
    """Independent primal four-coefficient solve for one eight-input macro."""
    r = len(target)
    dictionary = torch.zeros((r, 8, 4), dtype=target.dtype, device=target.device)
    directions = torch.tensor(DIRECTIONS, dtype=target.dtype, device=target.device)[codes]
    for lane in range(4):
        dictionary[:, pairs[lane], lane] = directions[:, lane]
    gram = torch.einsum('rni,nm,rmj->rij', dictionary, metric, dictionary)
    rhs = torch.einsum('rni,rn->ri', dictionary, target @ metric)
    coefficients = torch.linalg.solve(gram, rhs.unsqueeze(-1)).squeeze(-1)
    fitted = torch.einsum('rni,ri->rn', dictionary, coefficients)
    delta = fitted - target
    return fitted, ((delta @ metric) * delta).sum(-1)


def isolated_choices(target, inverse, pairs):
    normals = torch.tensor(NORMALS, dtype=target.dtype, device=target.device)
    local_c = inverse[pairs[:, :, None], pairs[:, None, :]]
    denominator = torch.einsum('ki,pij,kj->pk', normals, local_c, normals)
    violation = torch.einsum('rpi,ki->rpk', target[:, pairs], normals)
    costs = violation.square() / denominator[None]
    return costs.min(-1)


@torch.no_grad()
def refine_routes(weights, covariance, initial, mode='joint', sweeps=2, eta=.01,
                  shortlist=2, batch_rows=4):
    """Two sweeps, accepting only full-residual macro objective improvements.

    directions: fixed shared pairings, update row codes.
    routes: update shared pairings, preserve each row's four lane-code labels.
    joint: update both shared pairings and row codes.
    All pairings remain inside eight consecutive original inputs. The same
    candidate circuit supplies all formats. Offline time is separately charged.
    """
    if mode not in ('directions', 'routes', 'joint') or sweeps not in (1, 2) or shortlist != 2:
        raise ValueError('Unsupported frozen search configuration')
    w = weights.float()
    rows, n = w.shape
    pairs, codes = initial['pairs'].clone(), initial['codes'].clone()
    if (n % 8 or covariance.shape != (n, n) or codes.shape != (rows, n//2)
            or pairs.shape != (n//2, 2)
            or not torch.equal(pairs.reshape(-1, 8).sort(-1).values,
                               torch.arange(n, device=w.device).reshape(-1, 8))
            or codes.min() < 0 or codes.max() > 3):
        raise ValueError('Invalid eight-input format')
    a = covariance.float().clone()
    a.diagonal().add_(eta * a.diagonal().mean())
    current = initial['weight'].float().clone()
    if current.shape != w.shape or not torch.isfinite(current).all():
        raise ValueError('Invalid initial endpoint')
    base = current.clone()
    residual = (current - w) @ a
    objective = lambda value: float((((value-w) @ a) * (value-w)).sum())
    history = [objective(current)]
    pair_bank = torch.tensor(PAIRS, device=w.device)
    lookup = {p: i for i, p in enumerate(PAIRS)}
    matching_ids = torch.tensor([[lookup[p] for p in m] for m in pairings()], device=w.device)
    matching_bank = pair_bank[matching_ids]
    accepted, route_changes = 0, 0
    for sweep in range(sweeps):
        blocks = range(n//8) if sweep == 0 else range(n//8-1, -1, -1)
        for block in blocks:
            begin = 8*block
            metric = a[begin:begin+8, begin:begin+8]
            inverse = torch.linalg.inv(metric)
            previous = current[:, begin:begin+8].clone()
            # Exact target when every other macro is held at its current value.
            target = previous - residual[:, begin:begin+8] @ inverse
            old_pairs = pairs[4*block:4*block+4] - begin
            old_codes = codes[:, 4*block:4*block+4]
            proposals = [old_pairs]
            if mode != 'directions':
                cost, _ = isolated_choices(target, inverse, pair_bank)
                scores = cost.sum(0)[matching_ids].sum(-1)
                proposals += [matching_bank[i] for i in scores.argsort(stable=True)[:shortlist]]
            delta = previous-target
            best_score = float(((delta @ metric)*delta).sum())
            best = None
            for proposed in proposals:
                if mode == 'routes':
                    new_codes = old_codes
                else:
                    _, new_codes = isolated_choices(target, inverse, proposed)
                value, row_cost = fit_macro(target, metric, proposed, new_codes)
                if torch.equal(proposed, old_pairs):
                    # Preserve incumbent code choices wherever their exact fit is better.
                    incumbent, incumbent_cost = fit_macro(target, metric, old_pairs, old_codes)
                    keep = incumbent_cost <= row_cost
                    value = torch.where(keep[:, None], incumbent, value)
                    new_codes = torch.where(keep[:, None], old_codes, new_codes)
                    row_cost = torch.minimum(row_cost, incumbent_cost)
                score = float(row_cost.sum())
                if score < best_score - 1e-7*max(abs(best_score), 1e-12):
                    best_score = score
                    best = (value, proposed.clone(), new_codes.clone())
            if best is not None:
                value, chosen_pairs, chosen_codes = best
                change = value-previous
                current[:, begin:begin+8] = value
                residual.addmm_(change, a[begin:begin+8])
                pairs[4*block:4*block+4] = chosen_pairs+begin
                codes[:, 4*block:4*block+4] = chosen_codes
                route_changes += int(not torch.equal(chosen_pairs, old_pairs))
                accepted += 1
        # Recompute to prevent accumulated FP32 residual drift between sweeps.
        residual = (current-w) @ a
        history.append(objective(current))
        if history[-1] > history[-2]*(1+2e-4)+1e-8:
            raise FloatingPointError('Accepted macro search increased full objective')
    fitted, coefficients, fit_detail = fit_codes(weights, covariance, pairs, codes,
                                                eta=eta, batch_rows=batch_rows)
    final_objective = objective(fitted.float())
    # The format is shared across rows, so fallback is a whole-layer decision.
    fallback = not (torch.isfinite(fitted).all() and final_objective <= history[0]*(1+1e-5))
    if fallback:
        fitted, coefficients = initial['weight'].clone(), initial['coefficients'].clone()
        pairs, codes = initial['pairs'].clone(), initial['codes'].clone()
        final_objective = objective(base)
    return {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}, {
        'mode': mode, 'sweeps': sweeps, 'shortlist': shortlist,
        'objective_history_fp32': history, 'final_objective_after_cast': final_objective,
        'accepted_macro_updates': accepted, 'accepted_route_changes': route_changes,
        'changed_code_labels': int((codes != initial['codes']).sum()),
        'fallback_to_original': fallback, 'fit': fit_detail,
        'inference_format_changed': False, 'recovery_gradient_updates': 0,
        'objective': 'Full-layer anchored quadratic, conditional eight-input updates'}
