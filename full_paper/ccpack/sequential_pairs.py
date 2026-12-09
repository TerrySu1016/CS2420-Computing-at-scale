"""Sequential conditional pairing for one-shot four-direction column coding.

Error propagation is established (GPTQ/GPTVQ), not claimed as novel. The
experimental variable is adapting a row-shared pairing AFTER earlier errors
have been propagated. Inference retains the existing eight-input format.
"""
import torch

from ccpack.collision_codes import PAIRS, pairings, choose_codes, fit_codes
from ccpack.residual_routes import fit_macro, isolated_choices


def conditional_factor(covariance, eta=.01, reverse=False):
    n = len(covariance)
    if n % 8 or covariance.shape != (n, n) or eta <= 0:
        raise ValueError('Expected a square eight-aligned covariance and positive ridge')
    order = torch.arange(n, device=covariance.device).reshape(-1, 8)
    order = (order.flip(0) if reverse else order).flatten()
    a = covariance.float()[order[:, None], order[None, :]].clone()
    a.diagonal().add_(eta * a.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    upper = torch.linalg.cholesky(inverse).T.contiguous()
    return order, upper


def propagate_macro(current, value, upper, start):
    """Exact Schur update of still-free coordinates; previous macros are fixed."""
    end = start + 8
    before = current[:, start:end].clone()
    if end < current.shape[1]:
        transform = torch.linalg.solve_triangular(upper[start:end, start:end],
                                                  upper[start:end, end:], upper=True)
        current[:, end:].sub_((before - value) @ transform)
    current[:, start:end] = value


@torch.no_grad()
def sequential_codes(weights, covariance, *, learned=True, reverse=False,
                     eta=.01, shortlist=2, batch_rows=8):
    if shortlist != 2:
        raise ValueError('Frozen pilot uses a two-matching shortlist')
    original_pairs, original_codes, initial_detail = choose_codes(weights, covariance, eta=eta)
    order, upper = conditional_factor(covariance, eta, reverse)
    current = weights.float()[:, order].clone()
    rows, n = current.shape
    pairs, codes = original_pairs.clone(), original_codes.clone()
    pair_bank = torch.tensor(PAIRS, device=weights.device)
    lookup = {p: i for i, p in enumerate(PAIRS)}
    matching_ids = torch.tensor([[lookup[p] for p in m] for m in pairings()], device=weights.device)
    matching_bank = pair_bank[matching_ids]
    changes, costs = 0, []
    for start in range(0, n, 8):
        original_start = int(order[start])
        lane_start = original_start // 2
        local_upper = upper[start:start+8, start:start+8]
        local_inverse = local_upper.T @ local_upper
        metric = torch.linalg.inv(local_inverse)
        target = current[:, start:start+8].clone()
        static_pairs = original_pairs[lane_start:lane_start+4] - original_start
        proposals = [static_pairs]
        if learned:
            cost, _ = isolated_choices(target, local_inverse, pair_bank)
            ranking = cost.sum(0)[matching_ids].sum(-1).argsort(stable=True)
            proposals += [matching_bank[i] for i in ranking[:shortlist]]
        best = None
        for proposed in proposals:
            _, proposed_codes = isolated_choices(target, local_inverse, proposed)
            value, row_cost = fit_macro(target, metric, proposed, proposed_codes)
            # The fixed-pair control receives exactly the same code refinement.
            if torch.equal(proposed, static_pairs):
                old_codes = original_codes[:, lane_start:lane_start+4]
                old_value, old_cost = fit_macro(target, metric, proposed, old_codes)
                keep = old_cost <= row_cost
                value = torch.where(keep[:, None], old_value, value)
                proposed_codes = torch.where(keep[:, None], old_codes, proposed_codes)
                row_cost = torch.minimum(row_cost, old_cost)
            score = float(row_cost.sum())
            if best is None or score < best[0]:
                best = (score, value, proposed.clone(), proposed_codes.clone())
        score, value, chosen, chosen_codes = best
        if not torch.isfinite(value).all():
            raise FloatingPointError('Non-finite conditional fit')
        costs.append(score)
        changes += int(not torch.equal(chosen, static_pairs))
        pairs[lane_start:lane_start+4] = chosen + original_start
        codes[:, lane_start:lane_start+4] = chosen_codes
        propagate_macro(current, value, upper, start)
    fitted, coefficients, fit_detail = fit_codes(weights, covariance, pairs, codes,
                                                eta=eta, batch_rows=batch_rows)
    return {'weight': fitted, 'coefficients': coefficients, 'pairs': pairs, 'codes': codes}, {
        'learned_pairing': learned, 'reverse_macro_order': reverse,
        'shortlist': shortlist, 'changed_shared_pairings': changes,
        'macros': n//8, 'conditional_macro_cost_sum': sum(costs),
        'initial_proxy': initial_detail, 'global_refit': fit_detail,
        'inference_format_changed': False, 'gradient_updates': 0,
        'search': 'Static incumbent plus two proxy-ranked shared pairings; analytic local fits',
        'known_component': 'Schur-complement error propagation and constrained least squares'}
