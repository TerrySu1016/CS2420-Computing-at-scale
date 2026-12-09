import json
from pathlib import Path
import pytest
from hardware.cc_systolic_replay import ArrayConfig
from hardware.lm_cc_systolic import model_cost,three_of_four_cost
from hardware.scale_cc_systolic import endpoint_cost,packed_cost,architecture


@pytest.mark.parametrize('tokens,bw',[(1,128),(2048,128),(2048,256)])
def test_general_model_exactly_reproduces_previous_opt_result(tokens,bw):
    root=Path(__file__).resolve().parents[1]
    r=json.loads((root/'validation/results/gcp_replication_20261121k/seed-23.json').read_text())
    c=ArrayConfig(input_words=bw,value_bits=16)
    for method in ('dense','nm_ria_lsa_ls','channel_obs_w8_ls'):
        a=model_cost(r,method,tokens,c);b=endpoint_cost(r,method,tokens,c)
        for key in ('cold_cycles','tile_count','useful_macs','activation_words','metadata_bits'):
            assert a[key]==b[key]


def test_gated_producers_and_grouped_query_dimensions_are_counted():
    h,f,n,kv,vocab=64,128,2,16,256
    r=dict(model=dict(family='qwen2',hidden_size=h,intermediate_size=f,layers=n,
                     attention_heads=4,kv_heads=1,gated=False),
           dense_linear_macs_per_token_including_head=n*(2*h*h+2*kv*h+3*h*f)+vocab*h,
           methods={'channel':dict(layers=[dict(index=i,shape=[h,f],removed_columns=list(range(10)),retained_per_row=118) for i in range(n)])})
    c=ArrayConfig(rows=16,columns=16,input_words=32,value_bits=16)
    a=architecture(r)
    assert a['producers']==2 and a['kv']==16 and a['vocabulary']==vocab
    dense=endpoint_cost(r,'dense',8,c);channel=endpoint_cost(r,'channel',8,c)
    assert dense['useful_macs']-channel['useful_macs']==8*n*3*h*10
    assert dense['components']['ffn_producers']['useful_macs']==8*n*2*h*f


def test_general_packing_matches_frozen_three_of_four_cost():
    c=ArrayConfig(value_bits=16)
    a=three_of_four_cost(2048,8192,128,c);b=packed_cost(2048,8192,4,128,c)
    for k,v in b.items():assert a[k]==v


def test_bad_inventory_is_rejected():
    r=dict(model=dict(family='qwen2',hidden_size=64,intermediate_size=128,layers=2,
                     attention_heads=4,kv_heads=1),dense_linear_macs_per_token_including_head=1)
    with pytest.raises(ValueError):architecture(r)
