"""Frozen development-only promotion gate, with paired descriptive intervals."""
import numpy as np
from ccpack.nm_assignment import CANDIDATES, CONTROLS


def paired_interval(candidate, control, block=1):
    delta = np.asarray(candidate, dtype=float) - np.asarray(control, dtype=float)
    if delta.ndim != 1 or not len(delta) or not np.isfinite(delta).all():
        raise ValueError('Invalid paired losses')
    rng = np.random.default_rng(20261121)
    n = len(delta)
    # Circular moving blocks for adjacent WikiText windows; individual C4 docs.
    starts = rng.integers(0, n, size=(2000, (n + block - 1) // block))
    indices = ((starts[:, :, None] + np.arange(block)) % n).reshape(2000, -1)[:, :n]
    lower, upper = np.quantile(delta[indices].mean(1), [.025, .975])
    return {'mean_candidate_minus_control_nll': float(delta.mean()),
            'descriptive_paired_95_interval': [float(lower), float(upper)],
            'resamples': 2000, 'block_windows': block}


def promotion(records):
    result = {'stage': 'development screening only; not independent confirmation',
              'eligible': [], 'comparisons': {}, 'required_models': [0, 4]}
    by_index = {r['config']['model_index']: r for r in records}
    if set(by_index) != {0, 4} or len(records) != 2:
        raise ValueError('Two unique small-model records required')
    for r in records:
        if r['status'] != 'completed' or r['config']['smoke']:
            raise ValueError('Incomplete or smoke result cannot pass a scientific gate')
        if (r['config']['samples'], r['config']['length'], r['config']['seed']) != (128, 2048, 11):
            raise ValueError('Protocol mismatch')
        if set(r['methods']) != set(CONTROLS + CANDIDATES):
            raise ValueError('Missing method/control')
    if records[0]['source_sha256'] != records[1]['source_sha256']:
        raise ValueError('Source mismatch')
    for candidate in CANDIDATES:
        comparisons, passed = [], True
        for model_index in (0, 4):
            r = by_index[model_index]
            for dataset in ('wikitext_validation', 'c4_development'):
                entry = r['methods'][candidate]
                quality_ok = entry['relative_ppl_increase'][dataset] <= .10
                for control in CONTROLS:
                    stats = paired_interval(entry['compressed'][dataset]['window_nll'],
                        r['methods'][control]['compressed'][dataset]['window_nll'],
                        block=8 if dataset == 'wikitext_validation' else 1)
                    ok = quality_ok and stats['mean_candidate_minus_control_nll'] <= -.002
                    ok = ok and stats['descriptive_paired_95_interval'][1] < 0
                    passed &= ok
                    comparisons.append(dict(model_index=model_index, dataset=dataset, control=control,
                                            quality_ok=quality_ok, passed=bool(ok), **stats))
        result['comparisons'][candidate] = comparisons
        if passed:
            result['eligible'].append(candidate)
    result['scale_up_allowed'] = bool(result['eligible'])
    return result
