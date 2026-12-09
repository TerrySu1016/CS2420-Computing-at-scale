import numpy as np
from hardware.tiled_weight_stationary import execute_matrix


def test_multiple_row_column_tiles_bias_and_partial_ports_match_matrix_product():
    rng=np.random.default_rng(551)
    groups=[[7,1],[9],[3,0],[8],[2,6],[5,4]]
    w=rng.normal(size=(11,10));keep=np.zeros_like(w,dtype=bool)
    for group in groups:keep[np.arange(len(w)),rng.choice(group,len(w))]=True
    w*=keep;x=rng.normal(size=(13,10));bias=rng.normal(size=11)
    output,records=execute_matrix(w,keep,groups,x,bias,row_tile=4,column_tile=2,input_ports=4,partial_ports=2)
    np.testing.assert_allclose(output,x@w.T+bias,rtol=1e-12,atol=1e-12)
    assert len(records)==9 and any(r['initiation_interval']>1 for r in records)
    assert all(r['peak_partial_reads']<=2 and r['peak_partial_writes']<=2 for r in records)


def test_fp16_products_fp32_partial_sum_path():
    rng=np.random.default_rng(3);groups=[[0,3],[2,1],[4]]
    keep=np.zeros((7,5),dtype=bool)
    for group in groups:keep[np.arange(7),rng.choice(group,7)]=True
    w=(rng.normal(size=(7,5))*keep).astype(np.float16)
    x=rng.normal(size=(9,5)).astype(np.float16);bias=rng.normal(size=7).astype(np.float16)
    actual,_=execute_matrix(w,keep,groups,x,bias,row_tile=3,column_tile=2,input_ports=4,partial_ports=3,accumulator_dtype=np.float32)
    expected=x.astype(np.float64)@w.astype(np.float64).T+bias.astype(np.float64)
    np.testing.assert_allclose(actual,expected,rtol=1e-5,atol=1e-6)
