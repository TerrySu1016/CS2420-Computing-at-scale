"""Integer-matched development curves, reusing the phase-3 allocation proxy."""
import math
from .moderate import allocate_units, FAMILIES, matrix_shape


def tile_cap(ratio):
    if not .75 <= ratio <= 1:
        raise ValueError('Outside the declared development interval')
    return 12 * math.floor(5184 * ratio / 12 + 1e-10)


def balanced_units(n, maximum, total):
    if not 0 <= total <= n * maximum:
        raise ValueError('Infeasible budget')
    q, r = divmod(total, n)
    return [q + (i < r) for i in range(n)]


def cc_counts(cap, scores=None):
    if cap % 12 or not 3888 <= cap <= 5184:
        raise ValueError('Invalid tile cap')
    counts={f'{i}.{name}':matrix_shape(name)[1] for i in range(12) for name in FAMILIES}
    units=(5184-cap)//6
    stages=[([f'{i}.fc2' for i in range(12)],12),
            ([f'{i}.{name}' for i in range(12) for name in ['self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']],3)]
    for keys,limit in stages:
        use=min(units,len(keys)*limit)
        chosen=balanced_units(len(keys),limit,use) if scores is None else allocate_units([scores[k] for k in keys],limit,use)[0]
        for key,removed in zip(keys,chosen): counts[key]-=128*removed
        units-=use
    assert units==0
    return counts


def graph_widths(cap, scores):
    if cap % 12 or not 3888 <= cap <= 5184:
        raise ValueError('Invalid tile cap')
    removals=(5184-cap)//12
    chosen,_=allocate_units([scores[str(i)] for i in range(12)],12,removals)
    return [3072-128*x for x in chosen]


def graph_tiles(widths):
    if len(widths)!=12 or any(w<1536 or w>3072 or w%128 for w in widths):
        raise ValueError('Invalid FFN widths')
    return 1728+12*sum(w//128 for w in widths)
