"""Small exact grouping oracles and transparent storage/bandwidth bounds."""
import itertools
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix
from ccpack.core import make_groups, optimize_groups, retained_score


def exact_groups(scores, alpha, count, seconds=15):
    n = scores.shape[1]
    # Fixed equal-size groups: objective comparison isolates permutation only.
    if n != alpha * count: raise ValueError('This oracle uses equal-sized groups')
    candidates = list(itertools.combinations(range(n), alpha))
    values = np.array([scores[:, g].max(axis=1).sum() for g in candidates])
    incidence = np.zeros((n + 1, len(candidates)))
    for j, group in enumerate(candidates): incidence[list(group), j] = 1
    incidence[-1] = 1
    rhs = np.array([1.] * n + [count])
    started = time.perf_counter()
    result = milp(-values, integrality=np.ones(len(values)), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(csc_matrix(incidence), rhs, rhs),
                  options={'time_limit': seconds, 'mip_rel_gap': 1e-9})
    selected = None if result.x is None else [list(candidates[j]) for j in np.flatnonzero(result.x > .5)]
    return selected, {'solver_status': int(result.status), 'message': result.message,
                      'optimality_certified': result.status == 0,
                      'retained_upper_bound': None if getattr(result, 'mip_dual_bound', None) is None else -float(result.mip_dual_bound),
                      'candidate_count': len(candidates), 'seconds': time.perf_counter() - started}


def main():
    records = []
    for n, alpha, seed in itertools.product((12, 16), (2, 4), (0, 1)):
        rng = np.random.default_rng(seed)
        scores = rng.lognormal(size=(24, n)) ** 2
        initial = make_groups(n, n // alpha, alpha)
        optimized, search = optimize_groups(scores, initial, proposals=20 * n, seed=seed)
        exact, solver = exact_groups(scores, alpha, n // alpha)
        record = {'n': n, 'alpha': alpha, 'seed': seed,
                  'fixed_retained': retained_score(scores, initial),
                  'swap_retained': retained_score(scores, optimized),
                  'oracle_retained': None if exact is None else retained_score(scores, exact),
                  'search': search, **solver}
        if exact is not None and solver['optimality_certified']:
            assert record['swap_retained'] <= record['oracle_retained'] + 1e-7
        records.append(record)
        print(json.dumps(record), flush=True)
    hardware = []
    for alpha in (2, 4, 8):
        m, n, bits = 768, 768, 16
        groups = n // alpha
        weight_bits = m * groups * bits
        selector_bits = m * groups * (alpha.bit_length() - 1)
        map_bits = n * (n - 1).bit_length()
        valid_bits = m * groups
        hardware.append({'matrix_shape': [m, n], 'alpha': alpha,
                         'packed_slot_ratio': 1 / alpha,
                         'payload_ratio_with_selectors_map_valid': (weight_bits + selector_bits + map_bits + valid_bits) / (m * n * bits),
                         'unique_activation_words_per_token_dense': n,
                         'unique_activation_words_per_token_combined': n,
                         'input_delivery_cycles_at_128_words_per_cycle_lower_bound': (n + 127) // 128,
                         'qualification': 'Bounds only; no timing, routing, clock, area or energy validation'})
    result = {'grouping_oracles': records, 'hardware_accounting_examples': hardware,
              'scope': 'synthetic exact surrogate objective and arithmetic accounting; not model quality or hardware speedup'}
    out = ROOT / 'validation/results/oracle_and_bounds.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding='utf-8')


if __name__ == '__main__': main()
