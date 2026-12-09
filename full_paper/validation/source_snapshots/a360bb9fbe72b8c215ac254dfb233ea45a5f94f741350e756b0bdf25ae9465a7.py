import torch
from ccpack.budgeted_collision import choose_budget_codes
from ccpack.collision_codes import choose_codes


def test_extreme_budgets_reduce_to_established_endpoint_searches():
    torch.manual_seed(423)
    w, x = torch.randn(6, 16), torch.randn(40, 16)
    h = x.T @ x / len(x)
    for budget, directions in [(0, 2), (4, 4)]:
        pairs, codes, info = choose_budget_codes(w, h, budget)
        old_pairs, old_codes, old_info = choose_codes(w, h, directions)
        assert torch.equal(pairs, old_pairs) and torch.equal(codes, old_codes)
        assert abs(info['proxy_cost_sum'] / old_info['proxy_cost_sum'] - 1) < 1e-6


def test_budget_is_shared_across_rows_and_joint_beats_staged_proxy():
    torch.manual_seed(678)
    w, x = torch.randn(9, 24), torch.randn(65, 24)
    h = x.T @ x / len(x)
    values = {}
    for mode in ('joint', 'pair_first', 'fixed'):
        pairs, codes, info = choose_budget_codes(w, h, 2, mode=mode)
        rich = info['rich_pair_mask']
        assert torch.all(rich.reshape(-1, 4).sum(-1) == 2)
        assert torch.all(codes[:, ~rich] < 2)
        assert torch.equal(pairs.flatten().sort().values, torch.arange(24))
        assert torch.all(pairs.reshape(-1, 8) // 8 == torch.arange(3)[:, None])
        values[mode] = info['proxy_cost_sum']
    assert values['joint'] <= min(values['pair_first'], values['fixed']) + 1e-6
