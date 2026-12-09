import pytest
import torch
from ccpack.linear_combination import compress
from ccpack.lc_reuse import compress_reusing_cc

@pytest.mark.parametrize('points',[1,11])
@pytest.mark.parametrize('half',[False,True])
def test_reused_cc_reference_matches_full_lc_algorithm(points,half):
    device='cuda' if half else 'cpu'
    if half and not torch.cuda.is_available():pytest.skip('FP16 CUDA reference')
    torch.manual_seed(301)
    w=torch.randn(11,16,device=device)
    if half:w=w.half()
    x=torch.randn(100,16,device=device);h=x.T@x/100
    groups=[[0,3],[1,6],[2,8],[4,9]]+[[i] for i in [5,7,10,11,12,13,14,15]]
    keep=torch.ones_like(w,dtype=torch.bool);keep[:,[3,6,8,9]]=False
    cc,info=compress(w,h,groups,keep,method='cc',batch_rows=3)
    full,full_info=compress(w,h,groups,keep,points=points,batch_rows=3)
    reference={**info,'reuse_source':'fixture','reuse_endpoint_sha256':'verified-in-runner'}
    reused,reused_info=compress_reusing_cc(w,h,groups,keep,cc,reference,points=points,batch_rows=3)
    for key,value in full.items():
        if torch.is_tensor(value):torch.testing.assert_close(value,reused[key],rtol=0,atol=0)
        else:assert value==reused[key]
    for key in ('cc_objective_sum','selected_objective_sum','fallback_rows','max_solve_relative_residual'):
        assert full_info[key]==reused_info[key]
