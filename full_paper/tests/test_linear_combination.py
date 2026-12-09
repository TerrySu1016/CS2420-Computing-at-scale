import torch
from ccpack.linear_combination import compress,decode,fit_constraints,inverse_metric,directions,search_slopes,LCLinear
from ccpack.dual_ls import row_ls_dual


def test_cc_matches_existing_solver_and_lc_calibration_fallback():
    torch.manual_seed(413)
    w=torch.randn(8,12)
    x=torch.randn(70,12); h=x.T@x/70
    groups=[[0,1],[2,3],[4,5],[6],[7],[8],[9],[10],[11]]
    keep=torch.ones_like(w,dtype=torch.bool)
    keep[:,[1,3,5]]=False
    cc,info=compress(w,h,groups,keep,method='cc',batch_rows=3)
    expected=row_ls_dual(w,h,keep)
    torch.testing.assert_close(decode(cc),expected,rtol=2e-5,atol=3e-6)
    lc,info=compress(w,h,groups,keep,batch_rows=3)
    assert info['selected_objective_sum']<=info['cc_objective_sum']+1e-5
    assert lc['coefficients'].shape==(8,3)


def test_joint_solution_matches_direct_nullspace_primal_solve():
    torch.manual_seed(95)
    w=torch.randn(3,8);x=torch.randn(60,8);h=x.T@x
    a,inv=inverse_metric(h)
    pairs=torch.tensor([[0,3],[2,6]])
    c=torch.tensor([.75,1.75]);codes=torch.tensor([[0,2],[1,3],[2,0]])
    result,_,_,residual=fit_constraints(w,a,inv,pairs,c,codes)
    for r in range(3):
        b=torch.zeros(6,8)
        d=directions(c)[torch.arange(2),codes[r]]
        b[0,pairs[0]]=d[0];b[1,pairs[1]]=d[1]
        b[torch.arange(2,6),torch.tensor([1,4,5,7])]=1
        z=torch.linalg.solve(b@a@b.T,b@a@w[r])
        torch.testing.assert_close(result[r],z@b,rtol=2e-5,atol=3e-6)
    assert residual<1e-5


def test_refinement_never_worsens_its_declared_proxy():
    torch.manual_seed(511)
    w=torch.randn(9,6);x=torch.randn(80,6);_,inv=inverse_metric(x.T@x)
    pairs=torch.tensor([[0,1],[2,3],[4,5]])
    c,_,coarse=search_slopes(w,inv,pairs)
    cr,_,refined=search_slopes(w,inv,pairs,refined=True)
    assert refined['isolated_proxy_sum']<=coarse['isolated_proxy_sum']+1e-6
    assert cr.min()>=.25 and cr.max()<=4


def test_explicit_gpu_forward_includes_preadd_rounding_and_singletons():
    import pytest
    if not torch.cuda.is_available():pytest.skip('FP16 CUDA quality reference')
    device='cuda'
    e=dict(pairs=torch.tensor([[0,1],[2,3]],device=device),singles=torch.tensor([4],device=device),
           slopes=torch.tensor([1.5,.5],device=device,dtype=torch.float16),
           codes=torch.tensor([[2,3],[0,1]],device=device,dtype=torch.uint8),
           coefficients=torch.tensor([[.5,2.],[-1.,.25]],device=device,dtype=torch.float16),
           singleton_weights=torch.tensor([[1.],[-.5]],device=device,dtype=torch.float16),input_features=5,output_features=2)
    x=torch.tensor([[1.,2.,3.,4.,5.],[-2.,.5,4.,-2.,1.]],device=device,dtype=torch.float16)
    # Hand-evaluated four-stream algebra with exactly representable numbers.
    expected=torch.tensor([[9.,-2.5],[10.375,1.]],device=device,dtype=torch.float16)
    observed=LCLinear(e)(x)
    torch.testing.assert_close(observed,expected,rtol=0,atol=0)


def test_fixed_scale_ablation_has_unit_slopes():
    torch.manual_seed(12)
    w=torch.randn(4,6);x=torch.randn(40,6);_,inv=inverse_metric(x.T@x)
    c,_,info=search_slopes(w,inv,torch.tensor([[0,1],[2,3],[4,5]]),points=1)
    assert torch.equal(c,torch.ones_like(c)) and info['candidate_evaluations']==1


def test_preadd_rounding_is_observable_not_decoded_dense_equivalence():
    import pytest
    if not torch.cuda.is_available():pytest.skip('FP16 CUDA quality reference')
    e=dict(pairs=torch.tensor([[0,1]],device='cuda'),singles=torch.tensor([],dtype=torch.long,device='cuda'),
           slopes=torch.tensor([1.],dtype=torch.float16,device='cuda'),
           codes=torch.tensor([[2]],dtype=torch.uint8,device='cuda'),
           coefficients=torch.tensor([[3.]],dtype=torch.float16,device='cuda'),
           singleton_weights=torch.empty((1,0),dtype=torch.float16,device='cuda'),input_features=2,output_features=1)
    x=torch.tensor([[1.,2**-11]],dtype=torch.float16,device='cuda')
    assert LCLinear(e)(x).item()==3.
    assert torch.nn.functional.linear(x,decode(e).half()).item()==3.001953125
