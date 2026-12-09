from copy import deepcopy

import pytest
import torch

from ccpack.collision_codes import DIRECTIONS, choose_codes, fit_codes
from ccpack.residual_routes import fit_macro, refine_routes


def test_macro_solve_and_conditional_target_match_independent_full_objective():
    torch.manual_seed(925)
    w, x = torch.randn(5, 16), torch.randn(50, 16)
    h = x.T @ x/len(x) + .1*torch.eye(16)
    v = torch.randn_like(w)
    g = (v-w) @ h
    target = v[:, :8] - g[:, :8] @ torch.linalg.inv(h[:8, :8])
    pairs = torch.tensor([[0, 2], [1, 3], [4, 7], [5, 6]])
    codes = torch.randint(0, 4, (5, 4))
    fitted, _ = fit_macro(target, h[:8, :8], pairs, codes)
    for r in range(5):
        basis = torch.zeros(16, 4)
        for p in range(4):
            basis[pairs[p], p] = torch.tensor(DIRECTIONS[codes[r, p]])
        offset = torch.zeros(16)
        offset[8:] = v[r, 8:]
        expected = torch.linalg.solve(basis.T @ h @ basis, basis.T @ h @ (w[r]-offset))
        torch.testing.assert_close(fitted[r], (basis @ expected)[:8], rtol=2e-5, atol=2e-6)


@pytest.mark.parametrize('mode', ['directions', 'routes', 'joint'])
def test_search_preserves_format_and_full_objective(mode):
    torch.manual_seed(127)
    w, x = torch.randn(9, 24), torch.randn(50, 24)
    # Strong cross-macro correlation ensures this is not a block-diagonal test.
    x[:, 8:16] += 2*x[:, :8]
    h = x.T @ x/len(x)
    pairs, codes, _ = choose_codes(w, h)
    fit, coefficients, _ = fit_codes(w, h, pairs, codes)
    initial = dict(weight=fit, coefficients=coefficients, pairs=pairs, codes=codes)
    endpoint, detail = refine_routes(w, h, initial, mode=mode)
    assert detail['final_objective_after_cast'] <= detail['objective_history_fp32'][0]*(1+1e-5)
    assert not detail['inference_format_changed']
    assert torch.equal(endpoint['pairs'].reshape(-1, 8).sort(-1).values,
                       torch.arange(24).reshape(-1, 8))
    directions = torch.tensor(DIRECTIONS)[endpoint['codes']]
    expanded = (endpoint['coefficients'][..., None]*directions).reshape(9, 24)
    torch.testing.assert_close(endpoint['weight'][:, endpoint['pairs'].flatten()], expanded)
    if mode == 'directions':
        assert torch.equal(endpoint['pairs'], pairs)
    if mode == 'routes':
        assert torch.equal(endpoint['codes'], codes)


def test_gate_needs_both_models_all_probes_and_every_baseline():
    from validation.routing_graph.run_residual_routes import PROBES, METHODS, decide
    rows = []
    for model, ids in PROBES.items():
        for index in ids:
            rows.append({'model': model, 'block': index, 'fits': [
                {'method': m, 'rounded_forward': {'nmse': .089 if m in METHODS else .1}}
                for m in ('base', 'local_conditional', *METHODS)]})
    gate = {'geomean_ratio_max_each_model': .9, 'ratio_max_each_layer': 1.02}
    assert len(decide(rows, gate)['eligible_methods']) == 3
    assert not decide(rows[:-1], gate)['eligible_methods']
    bad = deepcopy(rows)
    bad[0]['fits'][1]['rounded_forward']['nmse'] = .04
    assert not decide(bad, gate)['eligible_methods']
