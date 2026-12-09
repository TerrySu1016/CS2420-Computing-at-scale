"""HSP-style mixed-candidate DP, explicitly not a new optimization algorithm.

One option per OPT-125M block: graph-consistent FFN pruning, or compensated
alpha-2 packing of fc2/q/k/out. Proxy costs reuse the measured half-width KL
with the same quadratic interpolation as the pure-method allocators.
Selector area is a global architecture cost, never a per-layer rebate.
"""
import itertools
import math


def candidates(cc_sensitivity, graph_sensitivity, mode='hybrid'):
    if mode not in ['graph', 'cc', 'hybrid']:
        raise ValueError('Unknown candidate restriction')
    result = []
    for i in range(12):
        graph = float(graph_sensitivity[str(i)])
        fc2 = float(cc_sensitivity[f'{i}.fc2'])
        names = ['self_attn.q_proj', 'self_attn.k_proj', 'self_attn.out_proj']
        attn = [float(cc_sensitivity[f'{i}.{n}']) for n in names]
        if any(not math.isfinite(x) or x < 0 for x in [graph, fc2, *attn]):
            raise ValueError('Sensitivity must be finite and nonnegative')
        options = [{'kind': 'dense', 'saved_units': 0, 'proxy': 0., 'block': i}]
        if mode in ['graph', 'hybrid']:
            options += [{'kind': 'graph', 'saved_units': 2 * u,
                         'proxy': graph * (u / 12) ** 2,
                         'width': 3072 - 128 * u, 'block': i} for u in range(1, 13)]
        if mode in ['cc', 'hybrid']:
            best = {}
            for u in range(13):
                for aa in itertools.product(range(4), repeat=3):
                    total = u + sum(aa)
                    if total == 0:
                        continue
                    cost = fc2 * (u / 12) ** 2 + sum(s * (v / 3) ** 2 for s, v in zip(attn, aa))
                    option = {'kind': 'cc', 'saved_units': total, 'proxy': cost,
                              'fc2_units': u, 'attention_units': dict(zip(names, aa)), 'block': i}
                    if total not in best or cost < best[total]['proxy'] - 1e-15:
                        best[total] = option
            options += [best[k] for k in sorted(best)]
        result.append(options)
    return result


def solve(candidate_lists, target_units):
    """Exact target work saving under a separable proxy; deterministic ties."""
    if not isinstance(target_units, int) or target_units < 0:
        raise ValueError('Target must be a nonnegative integer')
    dp = {0: (0., [])}
    for options in candidate_lists:
        nxt = {}
        for used, (cost, chosen) in dp.items():
            for option in options:
                units = option['saved_units']
                value = option['proxy']
                if not isinstance(units, int) or units < 0 or not math.isfinite(value) or value < 0:
                    raise ValueError('Invalid candidate')
                total = used + units
                if total > target_units:
                    continue
                candidate = cost + value
                if total not in nxt or candidate < nxt[total][0] - 1e-15:
                    nxt[total] = candidate, chosen + [option]
        dp = nxt
    if target_units not in dp:
        raise ValueError('Infeasible target')
    value, choices = dp[target_units]
    return {'proxy': value, 'choices': choices, 'saved_units': target_units}


def allocate(cap, cc_sensitivity, graph_sensitivity, mode='hybrid'):
    if cap % 12 or not 3888 <= cap <= 5184:
        raise ValueError('Invalid primary tile cap')
    result = solve(candidates(cc_sensitivity, graph_sensitivity, mode), (5184 - cap) // 6)
    result.update(mode=mode, tiles=cap,
                  selector_architecture_required=any(x['kind'] == 'cc' for x in result['choices']),
                  cost_scope='Equal tile work; globally provisioned selector area/clock and traffic remain external costs.')
    return result


def decode_choices(allocation):
    names = ['self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']
    counts = {f'{i}.{n}': 3072 if n == 'fc2' else 768 for i in range(12) for n in names}
    widths = [3072] * 12
    for choice in allocation['choices']:
        i = choice['block']
        if choice['kind'] == 'graph':
            widths[i] = choice['width']
        elif choice['kind'] == 'cc':
            counts[f'{i}.fc2'] -= 128 * choice['fc2_units']
            for name, units in choice['attention_units'].items():
                counts[f'{i}.{name}'] -= 128 * units
    graph_saved = sum(12 * (3072 - w) // 128 for w in widths)
    cc_saved = sum((3072 if k.endswith('.fc2') else 768) - n for k, n in counts.items()) * 6 // 128
    assert 5184 - graph_saved - cc_saved == allocation['tiles']
    return counts, widths
