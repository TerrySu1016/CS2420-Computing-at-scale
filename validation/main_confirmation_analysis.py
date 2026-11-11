"""Analyze only predeclared contrasts, retaining missing/unfavorable members."""
from collections import Counter
import math
import numpy as np
from validation.paired_inference import paired_interval


def document_series(record):
    if record['status'] != 'completed':
        raise ValueError('PPL endpoint did not complete')
    score = record['scores']['c4_confirmation']
    assert score['unit'] == 'independent_document_window'
    assert score['windows'] == 256 and score['scored_tokens'] == 256 * 2047
    assert score['dropped_tail_tokens'] == 0
    values = np.asarray(score['window_nll'], dtype=np.float64)
    assert values.shape == (256,) and np.isfinite(values).all()
    assert len(score['unit_ids']) == len(set(score['unit_ids'])) == 256
    assert math.isclose(values.mean(), score['nll_nats'], rel_tol=0., abs_tol=1e-12)
    assert math.isclose(math.exp(values.mean()), score['ppl'], rel_tol=1e-12)
    return score['unit_ids'], values


def analyze_declared_contrasts(contrasts, endpoints, series_provider, *, seeds=(5, 6, 7)):
    """The provider returns exact unit IDs and scores, or raises for missing data.

    Family sizes count all declarations even when a member fails. References
    can repeat only for a single dense model; compressed pipelines must match
    the seed axis. Threshold and direction are choices in the frozen launch.
    """
    assert list(seeds) == [5, 6, 7] and contrasts
    assert len({c['id'] for c in contrasts}) == len(contrasts)
    sizes = Counter(c['family'] for c in contrasts)
    for contrast in contrasts:
        assert contrast['scale'] in ['nll', 'accuracy']
        assert contrast['decision'] in ['upper_at_most', 'lower_at_least']
        assert math.isfinite(contrast['threshold'])
        for field in ['candidate_names', 'reference_names']:
            names = contrast[field]
            assert len(names) == len(seeds)
            selected = [endpoints[name] for name in names]
            assert len({p['model_folder'] for p in selected}) == 1
            if all(p['method'] == 'dense' for p in selected):
                assert len(set(names)) == 1 and all(p['seed'] is None for p in selected)
            else:
                assert [p['seed'] for p in selected] == list(seeds)
                assert len(set(names)) == len(seeds)
        assert endpoints[contrast['candidate_names'][0]]['model_folder'] == endpoints[contrast['reference_names'][0]]['model_folder']
    results = []
    for contrast in contrasts:
        result = {'declaration': contrast, 'family_size': sizes[contrast['family']], 'status': 'unavailable'}
        try:
            ids = None
            arrays = []
            for field in ['candidate_names', 'reference_names']:
                rows = []
                for name in contrast[field]:
                    item_ids, values = series_provider(name, contrast)
                    if ids is None:
                        ids = list(item_ids)
                    if list(item_ids) != ids:
                        raise ValueError('Unit identity/order differs across paired pipelines')
                    rows.append(values)
                arrays.append(np.asarray(rows, dtype=np.float64))
            interval = paired_interval(*arrays, candidate_ids=ids, reference_ids=ids,
                seed_ids=list(seeds), family_size=sizes[contrast['family']],
                scale=contrast['scale'], unit='document' if contrast['scale'] == 'nll' else 'benchmark_item')
            # PPL thresholds are ratios; accuracy thresholds use fractions
            # (e.g., -0.02 is a two percentage-point noninferiority margin).
            bounds = interval['ppl_ratio_family_95_interval'] if contrast['scale'] == 'nll' else interval['bonferroni_family_95_percentile_interval']
            points = interval['per_pipeline_ppl_ratio'] if contrast['scale'] == 'nll' else interval['per_pipeline_delta']
            upper = contrast['decision'] == 'upper_at_most'
            result.update(status='completed', inference=interval,
                point_pass_every_pipeline=all(p <= contrast['threshold'] if upper else p >= contrast['threshold'] for p in points),
                interval_pass_conditional_average=(bounds[1] <= contrast['threshold'] if upper else bounds[0] >= contrast['threshold']))
        except (FileNotFoundError, KeyError, ValueError, AssertionError) as exc:
            result['error'] = repr(exc)
        results.append(result)
    return {'contrasts': results, 'family_sizes': dict(sizes),
            'all_declared_contrasts_completed': all(r['status'] == 'completed' for r in results),
            'population_of_pipeline_seeds_inference': False}
