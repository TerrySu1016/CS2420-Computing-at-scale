"""CPU-only version of the audited group-service generation cost equations.

Issue choice does not depend on row count: both candidate makespans contain
the same row-fill term. Cache a one-row issue calendar and restore that term.
Model loading, PyTorch, calibration and hardware area are outside this module.
"""
from collections import Counter
from functools import lru_cache
import math
from hardware.aperiodic_schedule import schedule
from hardware.uniform_issue_schedule import uniform_schedule
from hardware.weight_stationary_schedule import preload_cycles


def profile(key, m, n, groups=None):
    if groups is None:
        groups = [[j] for j in range(n)]
    return {'key': key, 'm': m, 'n': n, 'chunks': [
        {'arities': list(map(len, groups[c:c + 128])),
         'mapped': groups[c:c + 128] != [[j] for j in range(c, c + len(groups[c:c + 128]))]}
        for c in range(0, len(groups), 128)]}


@lru_cache(maxsize=None)
def issue(arities, tokens, bandwidth):
    return (uniform_schedule(len(arities), arities[0], 1, tokens, bandwidth)
            if len(set(arities)) == 1 else schedule(arities, 1, tokens, bandwidth))


@lru_cache(maxsize=None)
def tile(arities, rows, n, tokens, bandwidth, mapped, cluster):
    a = issue(arities, tokens, bandwidth)
    p = preload_cycles(rows, arities, n, 128, mapped=mapped)
    return (a['compute_cycles'] + math.ceil(rows / cluster) - 1
            + a['calendar_preload_cycles'] + p['preload_cycles'], a['activation_words'])


def cost(ops, tokens, bandwidth, cluster):
    total = words = 0
    for op in ops:
        for rows, count in Counter(min(128, op['m'] - r) for r in range(0, op['m'], 128)).items():
            for chunk in op['chunks']:
                cycles, inputs = tile(tuple(chunk['arities']), rows, op['n'], tokens, bandwidth, chunk['mapped'], cluster)
                total += count * cycles
                words += count * inputs
    return {'cycles': total, 'activation_words': words}


def canonical_key(name):
    return name.split('.layers.', 1)[-1].removesuffix('.weight')


def tail_correction(ops, last_block, tokens, bandwidth, cluster, final_query):
    keys = {f'{last_block}.{n}' for n in ['self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2',
                                       'attn_shortcut_Q', 'mlp_shortcut_Q']} if final_query else set()
    chosen = [op for op in ops if canonical_key(op['key']) in keys | {'lm_head', 'project_out'}]
    return cost(chosen, 1, bandwidth, cluster)['cycles'] - cost(chosen, tokens, bandwidth, cluster)['cycles']


@lru_cache(maxsize=None)
def attention_head(length, tokens, bandwidth, cluster):
    return cost([profile('qk', length, 64), profile('av', 64, length)], tokens, bandwidth, cluster)['cycles']
