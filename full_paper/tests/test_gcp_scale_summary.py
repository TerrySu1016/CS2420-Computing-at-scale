import copy
import math
import pytest
from ccpack.nm_assignment import CONTROLS
from cluster.gcp.summarize_scale import analyze


def record(index, dense, penalty):
    def values(mean):
        return {'window_nll': [mean]*16, 'windows':16, 'nll_nats':mean, 'ppl':math.exp(mean)}
    datasets = ('wikitext_validation', 'c4_development')
    return {'status':'completed', 'config':{'model_index':index, 'smoke':False,
        'samples':128,'length':2048,'seed':11,'width':4,'max_windows':0},
        'source_sha256':{'science':'unchanged'}, 'data':{'data_manifest_sha256':'same',
            'calibration_token_sha256':'same', 'evaluation_token_sha256':{'all':'same'}},
        'model':{'family':'opt','model_id':f'test-opt-{index}'},
        'actual_parameter_count':100*(index+1), 'linear_macs_reduction_including_head':.05,
        'dense':{d:values(dense) for d in datasets},
        'methods':{m:{'status':'completed', 'compressed':{d:values(dense+penalty) for d in datasets},
            'relative_ppl_increase':{d:math.expm1(penalty) for d in datasets}} for m in CONTROLS}}


def test_scale_uses_compression_penalty_not_dense_improvement():
    records = [record(0, 2, .125), record(1, 1, .125), record(2, .5, .0625)]
    result = analyze(records)
    for trend in result['trends']:
        first, second = trend['adjacent_size_comparisons']
        assert first['change_in_compression_penalty_nats'] == pytest.approx(0)
        assert first['descriptive_paired_95_interval'] == pytest.approx([0, 0])
        assert second['change_in_compression_penalty_nats'] == pytest.approx(-.0625)
        assert trend['monotone_nonincreasing_observed_penalty'] is True
    partial = analyze(records[:2])
    assert all(t['monotone_nonincreasing_observed_penalty'] is None for t in partial['trends'])


@pytest.mark.parametrize('corruption', ['tokens', 'duplicate', 'source', 'incomplete', 'loss'])
def test_scale_rejects_unmatched_or_unreproducible_evidence(corruption):
    records = [record(0, 2, .125), record(1, 1, .125)]
    if corruption == 'tokens':
        records[1]['data']['evaluation_token_sha256'] = {'all':'changed'}
    elif corruption == 'duplicate':
        records[1] = copy.deepcopy(records[0])
    elif corruption == 'source':
        records[1]['source_sha256'] = {'science':'changed'}
    elif corruption == 'incomplete':
        records[1]['status'] = 'running'
    else:
        records[1]['dense']['wikitext_validation']['window_nll'][0] = 100
    with pytest.raises(ValueError):
        analyze(records)
