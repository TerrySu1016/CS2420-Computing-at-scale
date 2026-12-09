import numpy as np
import pytest
from hardware.cc_systolic_replay import ArrayConfig,periodic_cost
from hardware.shared_candidate_cost import shared_timing,shared_packed_cost,shared_trace
from hardware.scale_cc_systolic import packed_cost


def test_shared_calendar_matches_direct_token_events():
    for q in (4,8):
        cfg=ArrayConfig(rows=8,columns=16,input_words=16,partial_words=8,value_bits=16)
        g=cfg.columns//(q-1);t=17;s=shared_timing(g,q,t,cfg)
        actual={}
        for token in range(t):
            for group in range(g):
                cycle=token*s['initiation_interval']+group*(q-1)
                actual[cycle]=actual.get(cycle,0)+q
        assert sum(actual.values())==s['activation_words']==g*q*t
        assert max(actual.values())==s['peak_input_words']<=cfg.input_words


def test_sharing_changes_only_service_and_preserves_payload():
    cfg=ArrayConfig(input_words=192,value_bits=16)
    old=packed_cost(2048,8192,4,2048,cfg);new=shared_packed_cost(2048,8192,4,2048,cfg)
    assert new['activation_words']*3==old['activation_words']*2
    assert new['compute_cycles']<old['compute_cycles']
    assert new['cold_cycles']-new['compute_cycles']==old['cold_cycles']-old['compute_cycles']
    for key in ['useful_macs','tile_count','metadata_bits','weight_payload_bits','partial_read_words']:
        assert new[key]==old[key]
    # The stronger common interface removes the old input bottleneck too.
    cfg=ArrayConfig(input_words=256,value_bits=16)
    assert shared_packed_cost(2048,8192,4,2048,cfg)['cold_cycles']==packed_cost(2048,8192,4,2048,cfg)['cold_cycles']


def test_nonzero_padding_rejected():
    with pytest.raises(ValueError,match='Padding'):
        shared_trace(np.ones((8,8),dtype=np.float16),np.zeros((8,8),int),[list(range(8))],
                     np.ones((2,8),dtype=np.float16),np.zeros((2,8),np.uint32),8)
