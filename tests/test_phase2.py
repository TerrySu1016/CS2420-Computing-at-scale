import itertools
import numpy as np
import pytest
from ccpack.core import make_groups, validate_groups, retained_score
from ccpack.pair_cov import pair_cost,pair_objective,optimize_pair_groups
from validation.run_phase2 import budgets,tile_record,FAMILIES


def test_pair_residual_matches_independent_one_input_regression():
    rng=np.random.default_rng(124)
    for correlation in [-.95,0,.7,.999]:
        x=rng.normal(size=(300,2))
        x[:,1]=correlation*x[:,0]+np.sqrt(1-correlation**2)*x[:,1]
        x[:,0]*=3.2
        w=rng.normal(size=(11,2))
        h=x.T@x/len(x)
        energy=w*w*np.diag(h)[None,:]
        expected=0
        for weights in w:
            y=x@weights
            residuals=[]
            for keep in range(2):
                design=x[:,keep:keep+1]
                v=np.linalg.lstsq(design,y,rcond=None)[0]
                residuals.append(np.mean((y-design@v)**2))
            expected+=min(residuals)
        assert pair_cost(energy,h,[0,1])==pytest.approx(expected,rel=1e-10,abs=1e-12)


def test_diagonal_moments_recover_wanda_conflict_objective():
    rng=np.random.default_rng(5);e=rng.random((7,16));h=np.diag(rng.random(16)+.1)
    for count in [8,11,16]:
        groups=make_groups(16,count,2)
        assert pair_objective(e,h,groups)==pytest.approx(e.sum()-retained_score(e,groups))


def test_pair_search_preserves_budget_and_can_exploit_correlation():
    e=np.ones((3,4));h=np.eye(4)
    h[0,2]=h[2,0]=.95;h[1,3]=h[3,1]=.95
    groups,info=optimize_pair_groups(e,h,[[0,1],[2,3]],proposals=80,seed=3)
    validate_groups(groups,4,2)
    assert {tuple(sorted(g)) for g in groups}=={(0,2),(1,3)}
    assert info['pair_proxy_after']==pytest.approx(.585)
    assert info['pair_proxy_after']<info['pair_proxy_before']
    mixed=make_groups(4,3,2)
    optimized,info=optimize_pair_groups(e,h,mixed,proposals=50,seed=2)
    validate_groups(optimized,4,2)
    assert sorted(map(len,optimized))==[1,1,2]
    assert info['pair_proxy_after']<=info['pair_proxy_before']


def test_scope_overrides_and_hardware_include_untouched_operators():
    allocation=budgets({'fc1':.5,'0.fc1':1})
    assert allocation[(0,'fc1')]==1 and allocation[(1,'fc1')]==.5
    assert all(allocation[(i,'fc2')]==1 for i in range(12))
    records=[]
    for i in range(12):
        for name in FAMILIES:
            m,n=(3072,768) if name=='fc1' else (768,3072) if name=='fc2' else (768,768)
            records.append({'shape':[m,n],'groups':n//2 if name=='fc1' else n})
    result=tile_record(records)
    assert result['dense_tiles']==5184 and result['packed_tiles']==4320
    assert result['ideal_tile_speedup']==pytest.approx(1.2)
    with pytest.raises(ValueError):budgets({'fake':.5})
    with pytest.raises(ValueError):budgets({'fc1':.49})


def test_affine_compensation_against_augmented_design_and_constant_inputs():
    import torch
    from ccpack.affine import affine_row_ls
    rng=np.random.default_rng(98)
    x=rng.normal(size=(300,9))+rng.normal(size=(1,9))*3
    w=rng.normal(size=(4,9));bias=rng.normal(size=4)
    keep=np.zeros_like(w,dtype=bool)
    for row in keep:row[rng.choice(9,5,replace=False)]=True
    h=x.T@x/len(x);mean=x.mean(0);lam=.01*np.diag(h).mean()
    actual,offset=affine_row_ls(*[torch.tensor(v,dtype=torch.float32) for v in [w,bias,h,mean]],torch.tensor(keep))
    for row in range(len(w)):
        columns=np.flatnonzero(keep[row]);k=len(columns)
        design=np.column_stack([x[:,columns],np.ones(len(x))])/np.sqrt(len(x))
        reg=np.column_stack([np.sqrt(lam)*np.eye(k),np.zeros(k)])
        rhs=np.concatenate([(x@w[row]+bias[row])/np.sqrt(len(x)),np.sqrt(lam)*w[row,columns]])
        solution=np.linalg.lstsq(np.vstack([design,reg]),rhs,rcond=None)[0]
        np.testing.assert_allclose(actual[row,columns],solution[:-1],rtol=1e-4,atol=3e-5)
        assert offset[row].item()==pytest.approx(solution[-1],rel=1e-4,abs=5e-5)
    mu=torch.tensor([1.,2.,3.]);ww=torch.tensor([[3.,2.,1.]])
    a,b=affine_row_ls(ww,torch.tensor([4.]),mu[:,None]*mu[None,:],mu,torch.tensor([[True,False,True]]))
    torch.testing.assert_close(a@mu+b,ww@mu+4)
