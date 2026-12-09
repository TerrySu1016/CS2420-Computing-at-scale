"""Paired document/item intervals conditional on fixed compression pipelines.

The seed axis is NEVER flattened into the document axis. These intervals do
not estimate uncertainty over the population of calibration/training seeds.
"""
import math
import numpy as np


def paired_interval(candidate, reference, *, candidate_ids, reference_ids,
                    seed_ids, family_size, replicates=50000, rng_seed=24221110,
                    scale='nll', unit='document'):
    """Compare paired [pipeline, independent-unit] arrays with equal weighting.

    All pipelines see the same resampled documents/items in each replicate.
    The primary estimate averages the fixed pipelines before resampling units.
    Bonferroni percentile intervals use a prespecified complete contrast count.
    They are approximate bootstrap intervals, not finite-sample guarantees.
    """
    a, b = np.asarray(candidate, dtype=np.float64), np.asarray(reference, dtype=np.float64)
    if a.ndim != 2 or a.shape != b.shape or min(a.shape) < 1 or a.shape[1] < 2:
        raise ValueError('Expected equal nonempty [pipeline, unit] arrays, with at least two units')
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('Nonfinite paired scores')
    if list(candidate_ids) != list(reference_ids) or len(candidate_ids) != a.shape[1]:
        raise ValueError('Paired unit identities/order differ')
    if len(set(candidate_ids)) != len(candidate_ids):
        raise ValueError('Units must have unique identifiers')
    if len(seed_ids) != a.shape[0] or len(set(seed_ids)) != len(seed_ids):
        raise ValueError('Pipeline identifiers must be unique and match the seed axis')
    if not isinstance(family_size, int) or isinstance(family_size, bool) or family_size < 1:
        raise ValueError('A positive prespecified family size is required')
    if replicates < 1000 or replicates * .025 / family_size < 10:
        raise ValueError('Too few bootstrap tail samples for the specified family')
    if scale not in ['nll', 'accuracy'] or unit not in ['document', 'benchmark_item']:
        raise ValueError('Only independent-document NLL or paired benchmark-item accuracy is supported')
    if (scale, unit) not in [('nll', 'document'), ('accuracy', 'benchmark_item')]:
        raise ValueError('Window resampling is not document resampling')
    if scale == 'accuracy' and (not np.isin(a, [0., 1.]).all() or not np.isin(b, [0., 1.]).all()):
        raise ValueError('Accuracy inputs must be per-item binary correctness')
    delta = a - b
    unit_delta = delta.mean(axis=0)
    rng = np.random.default_rng(rng_seed)
    draws = np.empty(replicates, dtype=np.float64)
    per_seed_draws = np.empty((len(seed_ids), replicates), dtype=np.float64)
    for start in range(0, replicates, 500):
        stop = min(start + 500, replicates)
        indices = rng.integers(0, a.shape[1], size=(stop - start, a.shape[1]))
        draws[start:stop] = unit_delta[indices].mean(axis=1)
        for j in range(len(seed_ids)):
            per_seed_draws[j, start:stop] = delta[j, indices].mean(axis=1)
    tail = .025 / family_size
    interval = np.quantile(draws, [tail, 1 - tail]).tolist()
    nominal = np.quantile(draws, [.025, .975]).tolist()
    estimate = float(unit_delta.mean())
    result = {
        'estimate_candidate_minus_reference': estimate,
        'nominal_95_percentile_interval': nominal,
        'bonferroni_family_95_percentile_interval': interval,
        'family_size': family_size, 'per_contrast_confidence': 1 - .05 / family_size,
        'replicates': replicates, 'rng_seed': rng_seed, 'scale': scale, 'resampling_unit': unit,
        'units': a.shape[1], 'pipelines': a.shape[0], 'pipeline_ids': list(seed_ids),
        'per_pipeline_delta': delta.mean(axis=1).tolist(),
        'per_pipeline_candidate_mean': a.mean(axis=1).tolist(),
        'per_pipeline_reference_mean': b.mean(axis=1).tolist(),
        'per_pipeline_nominal_95_document_or_item_intervals':
            np.quantile(per_seed_draws, [.025, .975], axis=1).T.tolist(),
        'population_of_pipeline_seeds_inference': False,
        'conditional_on_fixed_pipelines': True,
        'scope': 'Approximate unit-sampling uncertainty for the average of these fixed pipelines; pipeline spread is descriptive.',
    }
    if scale == 'nll':
        result.update(ppl_geometric_mean_ratio=math.exp(estimate),
                      ppl_ratio_nominal_95_interval=[math.exp(x) for x in nominal],
                      ppl_ratio_family_95_interval=[math.exp(x) for x in interval],
                      per_pipeline_ppl_ratio=[math.exp(x) for x in delta.mean(axis=1)])
    return result
