import copy
import math
import pytest
from cluster.gcp.summarize_replication import analyze, METHODS, DATASETS


def evidence(seed, cc_ratio=1.02, channel_ratio=1.08):
    def evaluation(ratio):
        nll=3+math.log(ratio)
        return dict(window_nll=[nll]*64,windows=64,nll_nats=nll,ppl=math.exp(nll))
    result=dict(status='completed',model={'model_id':'facebook/opt-1.3b'},
        source_sha256={'source':'same'},auxiliary_source_sha256={'runner':'same'},
        data_manifest_sha256='same',data={},gradient_updates=0,
        config=dict(seed=seed,samples=128,length=2048,dtype='float16'),
        dense={d:evaluation(1) for d in DATASETS},methods={},seed_gate={'checks':{}})
    for method,width,ratio in zip(METHODS,(4,8,16),(cc_ratio,channel_ratio,1.03)):
        result['methods'][method]=dict(status='completed',
            layers=[dict(index=i,shape=[2048,8192],input_tokens=262144,covariance_sha256=str(i),
                         fits=1,width=width,retained_per_row=8192*(width-1)//width) for i in range(24)],
            compressed={d:evaluation(ratio) for d in DATASETS})
    for d in DATASETS:
        result['seed_gate']['checks'][d]=dict(cc_dense_ratio=cc_ratio,cc_matched_channel_ratio=cc_ratio/channel_ratio,
            quality_passed=cc_ratio<=1.05,matched_advantage_passed=cc_ratio/channel_ratio<=.99)
    result['seed_gate']['passed']=cc_ratio<=1.05 and cc_ratio/channel_ratio<=.99
    return result


def test_both_seeds_and_both_requirements_are_needed():
    assert analyze([evidence(23),evidence(37)])['gate_passed']
    assert not analyze([evidence(23),evidence(37,cc_ratio=1.06)])['gate_passed']
    assert not analyze([evidence(23),evidence(37,channel_ratio=1.02)])['gate_passed']


def test_cannot_drop_or_replace_the_losing_seed_or_mix_moments():
    with pytest.raises(ValueError,match='Both fixed'):
        analyze([evidence(23),evidence(23)])
    bad=copy.deepcopy(evidence(37))
    bad['methods'][METHODS[1]]['layers'][0]['covariance_sha256']='different'
    with pytest.raises(ValueError,match='moments'):
        analyze([evidence(23),bad])
