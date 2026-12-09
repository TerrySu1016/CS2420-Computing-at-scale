import itertools
import pytest

from ccpack.hybrid import allocate, decode_choices, solve
from ccpack.frontier import graph_widths


def test_solver_matches_enumeration_and_rejects_infeasible():
    options = [[{'saved_units': u, 'proxy': c} for u, c in layer]
               for layer in [[(0, 0.), (1, .8), (2, 1.2)], [(0, 0.), (2, .2)], [(0, 0.), (1, .3), (2, 1.1)]]]
    for target in range(7):
        feasible = [sum(x['proxy'] for x in choice) for choice in itertools.product(*options)
                    if sum(x['saved_units'] for x in choice) == target]
        assert solve(options, target)['proxy'] == pytest.approx(min(feasible))
    with pytest.raises(ValueError, match='Infeasible'):
        solve(options, 7)


def test_pure_graph_equivalence_and_mixed_proxy_bound():
    graph = {str(i): .02 + i * .003 for i in range(12)}
    cc = {f'{i}.{name}': .001 + ((i * 7 + j * 3) % 13) * .002
          for i in range(12) for j, name in enumerate(['fc2', 'self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj'])}
    for cap in [4920, 4656, 4536, 4404, 4320, 3888]:
        pure_graph = allocate(cap, cc, graph, 'graph')
        _, widths = decode_choices(pure_graph)
        assert widths == graph_widths(cap, graph)
        assert not pure_graph['selector_architecture_required']
        pure_cc = allocate(cap, cc, graph, 'cc')
        mixed = allocate(cap, cc, graph, 'hybrid')
        for record in [pure_cc, mixed]:
            decode_choices(record)
            assert record['selector_architecture_required'] == any(c['kind'] == 'cc' for c in record['choices'])
        assert mixed['proxy'] <= min(pure_graph['proxy'], pure_cc['proxy']) + 1e-12
