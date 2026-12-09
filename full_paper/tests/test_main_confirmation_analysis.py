import copy
import math
import numpy as np
import pytest
from validation.main_confirmation_analysis import document_series, analyze_declared_contrasts


def fixture_contrasts():
    endpoints = {'dense': {'method': 'dense', 'seed': None, 'model_folder': 'opt-125m'}}
    endpoints.update({f'cc{s}': {'method': 'cc_batch_obs', 'seed': s, 'model_folder': 'opt-125m'} for s in [5, 6, 7]})
    contrast = {'id': 'quality', 'family': 'ppl', 'scale': 'nll', 'benchmark': 'c4_confirmation',
                'decision': 'upper_at_most', 'threshold': 1.1,
                'candidate_names': ['cc5', 'cc6', 'cc7'], 'reference_names': ['dense'] * 3}
    return endpoints, [contrast]


def test_document_series_checks_real_ppl_summary_and_unit_count():
    score = {'unit': 'independent_document_window', 'windows': 256, 'scored_tokens': 256 * 2047,
             'dropped_tail_tokens': 0, 'window_nll': [3.] * 256, 'unit_ids': [f'doc{i}' for i in range(256)],
             'nll_nats': 3., 'ppl': math.exp(3.)}
    record = {'status': 'completed', 'scores': {'c4_confirmation': score}}
    assert len(document_series(record)[0]) == 256
    score['ppl'] *= 1.01
    with pytest.raises(AssertionError):
        document_series(record)


def test_failed_member_stays_in_multiplicity_family():
    endpoints, contrasts = fixture_contrasts()
    contrasts.append({**contrasts[0], 'id': 'unavailable'})
    def provider(name, contrast):
        if contrast['id'] == 'unavailable':
            raise FileNotFoundError('Preserved failed endpoint')
        return list(range(12)), np.full(12, 3. + (0.01 if name != 'dense' else 0.))
    result = analyze_declared_contrasts(contrasts, endpoints, provider)
    assert result['family_sizes'] == {'ppl': 2}
    assert not result['all_declared_contrasts_completed']
    first, second = result['contrasts']
    assert first['inference']['family_size'] == 2 and first['point_pass_every_pipeline']
    assert first['interval_pass_conditional_average'] and second['status'] == 'unavailable'


def test_pipeline_failure_cannot_be_hidden_by_average():
    endpoints, contrasts = fixture_contrasts()
    def provider(name, contrast):
        delta = {'dense': 0., 'cc5': 0., 'cc6': 0., 'cc7': math.log(1.2)}[name]
        return list(range(12)), np.full(12, 3. + delta)
    result, = analyze_declared_contrasts(contrasts, endpoints, provider)['contrasts']
    assert not result['point_pass_every_pipeline']
    assert result['interval_pass_conditional_average']


def test_reordered_units_are_unavailable_and_seeds_cannot_be_relabelled():
    endpoints, contrasts = fixture_contrasts()
    def provider(name, contrast):
        ids = list(range(12))
        return ids[::-1] if name == 'cc6' else ids, np.full(12, 3.)
    result, = analyze_declared_contrasts(contrasts, endpoints, provider)['contrasts']
    assert result['status'] == 'unavailable'
    endpoints['cc7']['seed'] = 6
    with pytest.raises(AssertionError):
        analyze_declared_contrasts(contrasts, endpoints, provider)
