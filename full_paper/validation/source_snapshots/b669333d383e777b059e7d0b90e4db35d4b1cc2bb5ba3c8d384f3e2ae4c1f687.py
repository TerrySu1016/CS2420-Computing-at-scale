import torch
from ccpack.collision_codes import choose_codes, fit_codes, reference_forward
from ccpack.shared_shift_codes import basis, choose_shift_codes, fit_shift_codes, shift_forward


def test_general_shared_slope_fit_matches_independent_primal_solution():
    torch.manual_seed(481)
    w, x = torch.randn(7, 16), torch.randn(42, 16)
    h = x.T @ x/len(x)
    pairs, codes, exponents, _ = choose_shift_codes(w, h)
    endpoint, _ = fit_shift_codes(w, h, pairs, codes, exponents)
    directions, _ = basis(exponents)
    a = h + .01*h.diag().mean()*torch.eye(16)
    for row in range(len(w)):
        d = torch.zeros(16, 8)
        for p in range(8):
            d[pairs[p], p] = directions[p, codes[row, p]]
        exact = torch.linalg.solve(d.T @ a @ d, d.T @ a @ w[row])
        torch.testing.assert_close(endpoint['coefficients'][row], exact, rtol=3e-5, atol=4e-6)
    torch.testing.assert_close(shift_forward(x, endpoint, False), x @ endpoint['weight'].T,
                               rtol=3e-5, atol=4e-6)


def test_zero_shift_is_exact_existing_format_and_fp16_shift_rounding_is_real():
    torch.manual_seed(38)
    w, x = torch.randn(5, 16), torch.randn(60, 16)
    h = x.T @ x/len(x)
    pairs, codes, _ = choose_codes(w, h)
    old, coefficients, _ = fit_codes(w, h, pairs, codes)
    endpoint, _ = fit_shift_codes(w, h, pairs, codes, torch.zeros(8, dtype=torch.long))
    torch.testing.assert_close(endpoint['weight'], old)
    torch.testing.assert_close(shift_forward(x, endpoint), reference_forward(x, coefficients, pairs, codes))
    tiny = {'coefficients': torch.tensor([[1.]], dtype=torch.float16), 'pairs': torch.tensor([[0, 1]]),
            'codes': torch.tensor([[2]]), 'exponents': torch.tensor([-1])}
    edge = torch.tensor([[0., 2**-24]])
    assert float(shift_forward(edge, tiny)) == 0.
    assert float(shift_forward(edge, tiny, False)) == 2**-25


def test_joint_search_contains_fixed_and_unit_proxy_controls():
    torch.manual_seed(449)
    w, x = torch.randn(11, 16), torch.randn(50, 16)
    h = x.T @ x/len(x)
    pairs, _, old = choose_codes(w, h)
    _, _, _, fixed = choose_shift_codes(w, h, 'fixed', pairs)
    selected, codes, exponents, joint = choose_shift_codes(w, h)
    assert joint['proxy_cost_sum'] <= fixed['proxy_cost_sum']+1e-5
    assert fixed['proxy_cost_sum'] <= old['proxy_cost_sum']+1e-5
    assert torch.equal(selected.reshape(-1, 8).sort(-1).values, torch.arange(16).reshape(-1, 8))
    assert exponents.shape == (8,) and codes.shape == (11, 8)
    assert not joint['equal_physical_cost_to_original']


def test_promotion_includes_rms_and_residual_controls_and_missing_probes():
    from copy import deepcopy
    from validation.routing_graph.run_shared_shift import PROBES, decide
    rows = [{'model': m, 'block': i, 'fits': [
        {'method': name, 'rounded_forward': {'nmse': score}}
        for name, score in [('base', .2), ('residual', .18), ('rms', .17), ('fixed', .15), ('joint', .14)]]}
        for m, ids in PROBES.items() for i in ids]
    gate = {'geomean_ratio_max_each_model': .9, 'ratio_max_each_layer': 1.02}
    assert decide(rows, gate)['selected_method'] == 'joint'
    assert not decide(rows[:-1], gate)['eligible_methods']
    bad = deepcopy(rows)
    bad[0]['fits'][2]['rounded_forward']['nmse'] = .1
    assert not decide(bad, gate)['eligible_methods']
