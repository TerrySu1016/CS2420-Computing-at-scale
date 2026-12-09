"""Joint pair matching and fixed pre-add-budget selection for development.

Uses established constrained-LS and combinatorial optimization components.
No first-of-kind claim is made for this hardware-constrained application.
"""
import torch
from ccpack.collision_codes import NORMALS, PAIRS, pairings


@torch.no_grad()
def choose_budget_codes(weights, covariance, rich_pairs=2, mode='joint', eta=.01, macro_batch=16):
    w, h = weights.float(), covariance.float()
    if (w.shape[1] % 8 or rich_pairs not in range(5) or mode not in ('joint', 'pair_first', 'fixed')
            or h.shape != (w.shape[1],) * 2):
        raise ValueError('Invalid shape, budget or mode')
    a = h.clone()
    a.diagonal().add_(eta * h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    normals = torch.tensor(NORMALS, device=w.device)
    candidates = torch.tensor(PAIRS, device=w.device)
    lookup = {pair: i for i, pair in enumerate(PAIRS)}
    matching_table = torch.tensor([[lookup[p] for p in matching] for matching in pairings()], device=w.device)
    output_pairs, output_codes, output_rich, objective = [], [], [], 0.
    for start in range(0, w.shape[1] // 8, macro_batch):
        end = min(start + macro_batch, w.shape[1] // 8)
        idx = 8 * torch.arange(start, end, device=w.device)[:, None, None] + candidates
        sub = inverse[idx[..., :, None], idx[..., None, :]]
        denominator = torch.einsum('ci,bpij,cj->bpc', normals, sub, normals)
        local = w[:, idx].permute(1, 0, 2, 3)
        cost = torch.einsum('brpi,ci->brpc', local, normals).square() / denominator[:, None]
        plain_cost, plain_choice = cost[..., :2].min(-1)
        rich_cost, rich_choice = cost.min(-1)
        plain_score, rich_score = plain_cost.sum(1), rich_cost.sum(1)
        plain_by_match = plain_score[:, matching_table]
        rich_by_match = rich_score[:, matching_table]
        gains = plain_by_match - rich_by_match
        # Stable order avoids arbitrary choices for equal-score resource plans.
        priority = gains.argsort(dim=-1, descending=True, stable=True)
        enabled = torch.zeros_like(gains, dtype=torch.bool)
        enabled.scatter_(-1, priority[..., :rich_pairs], True)
        plan_score = torch.where(enabled, rich_by_match, plain_by_match).sum(-1)
        if mode == 'joint':
            chosen = plan_score.argmin(-1)
        elif mode == 'pair_first':
            chosen = rich_by_match.sum(-1).argmin(-1)
        else:
            chosen = torch.zeros(end-start, device=w.device, dtype=torch.long)
        b = torch.arange(end-start, device=w.device)
        pair_ids, is_rich = matching_table[chosen], enabled[b, chosen]
        codes_plain = plain_choice.gather(2, pair_ids[:, None].expand(-1, len(w), -1))
        codes_rich = rich_choice.gather(2, pair_ids[:, None].expand(-1, len(w), -1))
        selected_codes = torch.where(is_rich[:, None], codes_rich, codes_plain)
        output_pairs.append(idx[b[:, None], pair_ids].reshape(-1, 2))
        output_codes.append(selected_codes.permute(1, 0, 2).reshape(len(w), -1))
        output_rich.append(is_rich.reshape(-1))
        objective += float(plan_score[b, chosen].sum())
    return torch.cat(output_pairs), torch.cat(output_codes, dim=1), {
        'rich_pair_mask': torch.cat(output_rich), 'proxy_cost_sum': objective,
        'mode': mode, 'rich_pairs_per_macro': rich_pairs}
