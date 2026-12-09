import numpy as np
import pytest
from hardware.cc_systolic_replay import ArrayConfig
from hardware.lm_cc_systolic import pack_three_of_four, three_of_four_cost
from hardware.tiled_weight_stationary import execute_tile


def test_all_deletion_positions_and_permuted_groups_execute_exactly():
    groups = np.array([[7,2,0,5],[1,6,3,4]])
    w = np.arange(1,33,dtype=np.float16).reshape(4,8)
    keep = np.ones_like(w,dtype=bool)
    for row in range(4):
        keep[row,groups[:,row]] = False
    w[~keep] = 0
    packed, selected, pairs = pack_three_of_four(w,keep,groups)
    x = np.arange(40,dtype=np.float64).reshape(5,8)/8
    result, detail = execute_tile(packed,selected,pairs,x,np.zeros((5,4)),
                                  input_ports=4,partial_read_ports=4,partial_write_ports=4)
    np.testing.assert_array_equal(result,x@w.astype(np.float64).T)
    assert detail['arithmetic_macs'] == 5*4*6
    assert detail['partial_sum_reads'] == detail['partial_sum_writes'] == 20


def test_complete_groups_padding_and_duplicate_deliveries_are_charged():
    cfg = ArrayConfig(rows=4,columns=8,input_words=8,value_bits=16)
    r = three_of_four_cost(5,12,32,cfg)
    assert r['tile_count'] == 4  # two row tiles by two group tiles
    assert r['activation_words'] == 2*32*18  # 3 groups, six deliveries each
    assert r['useful_macs'] == 5*32*9
    assert r['weight_payload_bits'] == 4*4*8*16
    assert r['issue_interval_tile_counts'] == {'2':2,'1':2}
    assert r['cold_cycles'] == sum(r[k] for k in ('compute_cycles','transport_cycles','install_cycles'))


def test_bandwidth_can_reverse_the_compute_ranking():
    narrow = three_of_four_cost(128,512,2048,ArrayConfig(value_bits=16,input_words=128))
    wide = three_of_four_cost(128,512,2048,ArrayConfig(value_bits=16,input_words=256))
    assert narrow['cold_cycles'] > wide['cold_cycles']
    assert narrow['activation_words'] == wide['activation_words']
    assert wide['issue_interval_tile_counts'] == {'1':4}


def test_invalid_support_or_partition_is_rejected():
    w = np.ones((4,8),dtype=np.float16)
    keep = np.ones_like(w,dtype=bool)
    with pytest.raises(ValueError):
        pack_three_of_four(w,keep,[[0,1,2,3],[4,5,6,7]])
    with pytest.raises(ValueError):
        pack_three_of_four(w,keep,[[0,1,2,3],[4,5,6,6]])
