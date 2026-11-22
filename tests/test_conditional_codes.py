import torch
from ccpack.collision_codes import choose_codes, fit_codes
from ccpack.conditional_codes import joint_macro_cost, refine_codes


def test_joint_cost_matches_direct_constrained_reconstruction():
    torch.manual_seed(61)
    w, x = torch.randn(9, 8), torch.randn(24, 8)
    h = x.T @ x / len(x)
    pairs, codes, _ = choose_codes(w, h)
    fitted, _, _ = fit_codes(w, h, pairs, codes)
    a = h + .01*h.diag().mean()*torch.eye(8)
    order = pairs.flatten()
    c = torch.linalg.inv(a)[order][:, order].expand(len(w), -1, -1)
    actual = joint_macro_cost(w[:, order], c, codes)
    exact = ((w-fitted) @ a * (w-fitted)).sum(-1)
    torch.testing.assert_close(actual, exact, rtol=2e-5, atol=2e-6)


def test_bounded_recoding_preserves_format_and_improves_declared_proxy():
    torch.manual_seed(163)
    w, x = torch.randn(12, 16), torch.randn(24, 16)
    h = x.T @ x / len(x)
    pairs, codes, _ = choose_codes(w, h)
    refined, detail = refine_codes(w, h, pairs, codes, macro_batch=1)
    assert refined.shape == codes.shape and refined.min() >= 0 and refined.max() <= 3
    assert detail['final_joint_proxy'] <= detail['initial_joint_proxy'] + 1e-5
    assert detail['changed_codes'] > 0 and not detail['inference_format_changed']
