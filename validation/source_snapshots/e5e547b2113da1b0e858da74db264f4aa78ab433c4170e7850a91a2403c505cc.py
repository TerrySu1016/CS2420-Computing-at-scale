"""Development screen for calibrated bounded-degree input routing.

Overlapping windows, matching, and anchored LS are established components.
This module makes no claim of algorithmic novelty or equal physical cost.
"""
from functools import lru_cache
import itertools

import numpy as np
import torch


PARTITION = ((0, 1, 2), (1, 2, 3), (4, 5, 6), (5, 6, 7))
RING = ((0, 1, 2), (2, 3, 4), (4, 5, 6), (6, 7, 0))
SUPPORTS = tuple(itertools.combinations(range(8), 4))


def routes(graph):
    """Enumerate collision-free lane assignments, one per distinct support."""
    if len(graph) != 4 or any(len(s) != 3 or len(set(s)) != 3 for s in graph):
        raise ValueError('Four distinct three-candidate lanes are required')
    if set(itertools.chain.from_iterable(graph)) != set(range(8)):
        raise ValueError('All eight logical inputs must be represented')
    result = {}
    for values in itertools.product(*graph):
        if len(set(values)) == 4:
            result.setdefault(tuple(sorted(values)), values)
    return result


@lru_cache(maxsize=1)
def banks():
    """35 exhaustive partitions and 35 seeded distinct ring support families.

    All 4+4 partitions are searched for the control. The ring bank is a
    deliberately bounded subset of possible permutations, frozen at seed 421.
    Both searches evaluate 35 graph mappings; support evaluations differ.
    """
    partition = []
    for other in itertools.combinations(range(1, 8), 3):
        left = (0,) + other
        right = tuple(i for i in range(8) if i not in left)
        perm = left + right
        partition.append(tuple(tuple(perm[i] for i in lane) for lane in PARTITION))
    rings, seen = [], set()
    rng = np.random.default_rng(421)
    perm = tuple(range(8))
    while len(rings) < 35:
        graph = tuple(tuple(perm[i] for i in lane) for lane in RING)
        family = tuple(sorted(routes(graph)))
        if family not in seen:
            rings.append(graph)
            seen.add(family)
        perm = tuple(int(i) for i in rng.permutation(8))
    return {'partition': tuple(partition), 'ring': tuple(rings)}


@torch.no_grad()
def conditional_costs(weights, covariance, eta=.01, macro_batch=16):
    """Exact cost of each four-deletion set with all OUTSIDE inputs retained.

    This is a local selection proxy, not the jointly pruned model's LS loss.
    Its identity is w_D^T (A^{-1}_{DD})^{-1} w_D, A = H + lambda I.
    """
    w, h = weights.float(), covariance.float()
    if w.shape[1] % 8 or h.shape != (w.shape[1],) * 2 or eta <= 0:
        raise ValueError('Invalid dimensions or ridge')
    a = h.clone()
    a.diagonal().add_(eta * h.diagonal().mean())
    inverse = torch.cholesky_inverse(torch.linalg.cholesky(a))
    deletes = torch.tensor([tuple(i for i in range(8) if i not in s)
                            for s in SUPPORTS], device=w.device)
    output = torch.empty(w.shape[1] // 8, len(w), len(SUPPORTS), device=w.device)
    for start in range(0, len(output), macro_batch):
        end = min(start + macro_batch, len(output))
        idx = 8 * torch.arange(start, end, device=w.device)[:, None, None] + deletes
        sub = inverse[idx[..., :, None], idx[..., None, :]]
        precision = torch.cholesky_inverse(torch.linalg.cholesky(sub))
        local = w[:, idx].permute(1, 0, 2, 3)
        output[start:end] = torch.einsum('brsi,bsij,brsj->brs', local, precision, local)
    if not torch.isfinite(output).all() or output.min() < -1e-5:
        raise FloatingPointError('Invalid conditional cost')
    return output


@torch.no_grad()
def choose_support(costs, family):
    """One graph shared across output rows in each contiguous input macro."""
    if costs.ndim != 3 or costs.shape[-1] != 70:
        raise ValueError('Expected [input macros, output rows, 70 supports]')
    supports = torch.tensor(SUPPORTS, device=costs.device)
    if family == 'unrestricted':
        choice = costs.argmin(-1)
        graph_ids = None
        objective = costs.min(-1).values.sum(1)
    else:
        graph_bank = banks()[family]
        support_index = {s: i for i, s in enumerate(SUPPORTS)}
        best = torch.full((len(costs),), float('inf'), device=costs.device)
        graph_ids = torch.zeros(len(costs), dtype=torch.long, device=costs.device)
        choice = torch.zeros(costs.shape[:2], dtype=torch.long, device=costs.device)
        for index, graph in enumerate(graph_bank):
            allowed = torch.tensor(sorted(support_index[s] for s in routes(graph)), device=costs.device)
            minimum, local_choice = costs[:, :, allowed].min(-1)
            objective = minimum.sum(1)
            improve = objective < best
            best[improve] = objective[improve]
            graph_ids[improve] = index
            choice[improve] = allowed[local_choice[improve]]
        objective = best
    columns = supports[choice] + 8 * torch.arange(len(costs), device=costs.device)[:, None, None]
    columns = columns.permute(1, 0, 2).reshape(costs.shape[1], -1)
    keep = torch.zeros((costs.shape[1], len(costs) * 8), device=costs.device, dtype=torch.bool)
    keep.scatter_(1, columns, True)
    return keep, {'graph_ids': None if graph_ids is None else graph_ids.cpu().tolist(),
                  'proxy_cost_sum': float(objective.sum()),
                  'support_ids': choice.cpu(), 'family': family}


def compile_routes(keep, family, graph_ids):
    """CPU reference compiler with an explicit distinct-input check."""
    mask = keep.cpu().numpy().reshape(len(keep), -1, 8)
    if mask.shape[1] != len(graph_ids):
        raise ValueError('One graph ID per input macro is required')
    columns = np.empty((len(mask), mask.shape[1], 4), dtype=np.int64)
    selectors = np.empty_like(columns)
    graph_bank = banks()[family]
    for block, graph_id in enumerate(graph_ids):
        graph = graph_bank[graph_id]
        table = routes(graph)
        for row in range(len(mask)):
            support = tuple(np.flatnonzero(mask[row, block]).tolist())
            if support not in table:
                raise ValueError('Support is not executable by its graph')
            route = table[support]
            columns[row, block] = np.array(route) + block * 8
            selectors[row, block] = [graph[lane].index(i) for lane, i in enumerate(route)]
    return torch.from_numpy(columns.reshape(len(mask), -1)), torch.from_numpy(selectors)
