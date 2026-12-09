import itertools

import pytest
import torch

from ccpack.routing_graph import (PARTITION, RING, SUPPORTS, banks, choose_support,
                                  compile_routes, conditional_costs, routes)


def test_support_families_and_routing_constraints():
    base, ring = set(routes(PARTITION)), set(routes(RING))
    assert (len(base), len(ring), len(base & ring), len(ring - base), len(base - ring)) == (36, 46, 28, 18, 8)
    for family, graphs in banks().items():
        assert len(graphs) == 35
        assert len({tuple(sorted(routes(g))) for g in graphs}) == 35
        for graph in graphs:
            assert max(list(itertools.chain.from_iterable(graph)).count(i) for i in range(8)) == 2
            for support, route in routes(graph).items():
                assert len(set(route)) == 4 and set(route) == set(support)
                assert all(v in graph[j] for j, v in enumerate(route))


def test_all_conditional_costs_match_independent_primal_ls():
    torch.manual_seed(87)
    w, x = torch.randn(3, 16), torch.randn(55, 16)
    h = x.T @ x / len(x)
    actual = conditional_costs(w, h)
    a = h + .01 * h.diag().mean() * torch.eye(16)
    for block in range(2):
        for pattern, support in enumerate(SUPPORTS):
            deleted = {8 * block + i for i in range(8) if i not in support}
            k = [i for i in range(16) if i not in deleted]
            fitted = torch.zeros_like(w)
            fitted[:, k] = torch.linalg.solve(a[k][:, k], (w @ a)[:, k].T).T
            delta = fitted - w
            expected = ((delta @ a) * delta).sum(1)
            torch.testing.assert_close(actual[block, :, pattern], expected, rtol=1e-5, atol=2e-6)


def test_graph_search_and_packed_matvec_match_exhaustive_reference():
    torch.manual_seed(918)
    costs = torch.rand(2, 5, 70)
    index = {s: i for i, s in enumerate(SUPPORTS)}
    for family in ('partition', 'ring'):
        keep, info = choose_support(costs, family)
        expected = []
        for block in range(2):
            values = [costs[block, :, [index[s] for s in routes(g)]].min(-1).values.sum()
                      for g in banks()[family]]
            expected.append(int(torch.stack(values).argmin()))
        assert info['graph_ids'] == expected
        columns, selectors = compile_routes(keep, family, info['graph_ids'])
        assert torch.all(keep.sum(1) == 8)
        assert torch.all((selectors >= 0) & (selectors < 3))
        w, inputs = torch.randn(5, 16) * keep, torch.randn(7, 16)
        packed = w.gather(1, columns)
        simulated = (inputs[:, columns] * packed).sum(-1)
        torch.testing.assert_close(simulated, inputs @ w.T)
    invalid = torch.zeros(5, 16, dtype=torch.bool)
    with pytest.raises(ValueError, match='not executable'):
        compile_routes(invalid, 'ring', [0, 0])


def test_promotion_cannot_ignore_missing_layers_or_failed_routing():
    from copy import deepcopy
    from validation.routing_graph.run_screen import PROBES, decide
    records = []
    for model, layers in PROBES.items():
        for layer in layers:
            records.append({'model': model, 'block': layer, 'fits': [
                {'method': method, 'development': {'nmse': nmse},
                 'routing_audit': {'passed': True}}
                for method, nmse in [('partition', .1), ('ring', .079), ('unrestricted', .06)]]})
    gate = {'geomean_nmse_ratio_max_each_model': .8, 'nmse_ratio_max_each_probe': 1.05}
    assert decide(records, gate)['promote_to_whole_model_pilot']
    assert not decide(records[:-1], gate)['promote_to_whole_model_pilot']
    bad = deepcopy(records)
    bad[0]['fits'][1]['routing_audit']['passed'] = False
    assert not decide(bad, gate)['promote_to_whole_model_pilot']
    bad = deepcopy(records)
    bad[-1]['fits'][1]['development']['nmse'] = .2
    assert not decide(bad, gate)['promote_to_whole_model_pilot']
    with pytest.raises(ValueError, match='Duplicate'):
        decide(records + records[:1], gate)
