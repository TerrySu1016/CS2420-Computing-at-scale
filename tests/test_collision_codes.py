import pytest
import torch

from ccpack.collision_codes import (DIRECTIONS, choose_codes, fit_codes, pairings,
                                    reference_forward)
from ccpack.dual_ls import row_ls_dual


def test_all_matchings_are_distinct_and_complete():
    bank = pairings()
    assert len(bank) == len(set(bank)) == 105
    assert all(sorted(i for pair in matching for i in pair) == list(range(8)) for matching in bank)


def test_general_constraints_match_independent_primal_solution():
    torch.manual_seed(816)
    w, x = torch.randn(7, 16), torch.randn(40, 16)
    h = x.T @ x / len(x)
    a = h + .01 * h.diag().mean() * torch.eye(16)
    pairs, codes, _ = choose_codes(w, h)
    fitted, coefficients, _ = fit_codes(w, h, pairs, codes)
    for row in range(len(w)):
        dictionary = torch.zeros(16, 8)
        for i, pair in enumerate(pairs):
            dictionary[pair, i] = torch.tensor(DIRECTIONS[int(codes[row, i])])
        exact = torch.linalg.solve(dictionary.T @ a @ dictionary, dictionary.T @ a @ w[row])
        torch.testing.assert_close(coefficients[row], exact, rtol=2e-5, atol=2e-6)
        torch.testing.assert_close(fitted[row], dictionary @ exact, rtol=2e-5, atol=2e-6)
    torch.testing.assert_close(reference_forward(x, coefficients, pairs, codes), x @ fitted.T,
                               rtol=2e-5, atol=3e-6)


def test_axis_only_codes_equal_standard_support_ls():
    torch.manual_seed(775)
    w, x = torch.randn(5, 16), torch.randn(60, 16)
    h = x.T @ x / len(x)
    pairs, codes, _ = choose_codes(w, h, direction_count=2)
    fitted, coefficients, _ = fit_codes(w, h, pairs, codes)
    mask = torch.zeros_like(w, dtype=torch.bool)
    mask.scatter_(1, pairs[torch.arange(8)[None], codes], True)
    torch.testing.assert_close(fitted, row_ls_dual(w, h, mask), rtol=2e-5, atol=3e-6)
    broken = pairs.clone()
    broken[1] = broken[0]
    with pytest.raises(ValueError, match='Invalid pair'):
        fit_codes(w, h, broken, codes)


def test_reference_preserves_fp16_preadd_rounding():
    # The added signal 1 + 2^-12 rounds to 1 in FP16 before multiplication.
    x = torch.tensor([[1., 2**-12]], dtype=torch.float32)
    coefficients = torch.tensor([[1.]], dtype=torch.float16)
    pairs, codes = torch.tensor([[0, 1]]), torch.tensor([[2]])
    rounded = reference_forward(x, coefficients, pairs, codes, round_preadds=True)
    ideal = reference_forward(x, coefficients, pairs, codes, round_preadds=False)
    assert float(rounded) == 1. and float(ideal) == 1. + 2**-12


def test_promotion_requires_strong_control_and_rounded_forward():
    from copy import deepcopy
    from validation.routing_graph.run_codes import PROBES, decide
    records = []
    for model, layers in PROBES.items():
        for layer in layers:
            records.append({'model': model, 'block': layer, 'fits': [
                {'method': name, 'development': {'nmse': value}, 'rounded_forward': {'nmse': value}}
                for name, value in [('axis_two', .2), ('partition_reused', .1), ('sum_difference_four', .079)]]})
    gate = {'geomean_ratio_max_each_model': .8, 'ratio_max_each_layer': 1.05}
    assert decide(records, gate)['promote_to_whole_model_pilot']
    assert not decide(records[:-1], gate)['promote_to_whole_model_pilot']
    bad = deepcopy(records)
    for r in bad:
        r['fits'][2]['rounded_forward']['nmse'] = .15
    assert not decide(bad, gate)['promote_to_whole_model_pilot']
    # Better than weak axis-only controls is insufficient.
    bad = deepcopy(records)
    for r in bad:
        r['fits'][2]['development']['nmse'] = .13
        r['fits'][2]['rounded_forward']['nmse'] = .13
    assert not decide(bad, gate)['promote_to_whole_model_pilot']
