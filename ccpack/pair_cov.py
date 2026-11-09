"""Covariance-aware pair proxy for development, without a novelty claim.

For two standardized inputs, the exact undamped, no-intercept, one-survivor
LS residual is the smaller squared-Wanda energy times (1 - correlation^2).
Summing pair residuals ignores correlations between different groups. This
is not the exact full-layer LS objective or a guarantee about task quality.
"""
import numpy as np
from ccpack.core import validate_groups


def pair_cost(energies, second_moment, group):
    if len(group)==1:return 0.
    if len(group)!=2:raise ValueError('Only singleton/pair groups are supported')
    i,j=group
    denominator=second_moment[i,i]*second_moment[j,j]
    corr2=float(np.clip(second_moment[i,j]**2/denominator,0,1)) if denominator>0 else 0.
    return float(np.minimum(energies[:,i],energies[:,j]).sum()*(1-corr2))


def pair_objective(energies, second_moment, groups):
    return float(sum(pair_cost(energies,second_moment,g) for g in groups))


def optimize_pair_groups(energies, second_moment, groups, *, proposals=None, seed=0):
    energies=np.asarray(energies,dtype=np.float64)
    h=np.asarray(second_moment,dtype=np.float64)
    if energies.ndim!=2 or h.shape!=(energies.shape[1],)*2:
        raise ValueError('Mismatched score/moment shape')
    if not np.isfinite(energies).all() or not np.isfinite(h).all() or (energies<0).any():
        raise ValueError('Invalid energies or moments')
    if not np.allclose(h,h.T,rtol=1e-6,atol=1e-8) or (h.diagonal()<0).any():
        raise ValueError('Second moment must be symmetric with nonnegative diagonal')
    result=[list(g) for g in groups]
    validate_groups(result,energies.shape[1],2)
    values=np.array([pair_cost(energies,h,g) for g in result])
    before=float(values.sum());accepted=0
    rng=np.random.default_rng(seed)
    if len(result)>1:
        for _ in range(proposals if proposals is not None else 4*energies.shape[1]):
            a,b=rng.choice(len(result),2,replace=False)
            ia,ib=rng.integers(len(result[a])),rng.integers(len(result[b]))
            result[a][ia],result[b][ib]=result[b][ib],result[a][ia]
            va,vb=pair_cost(energies,h,result[a]),pair_cost(energies,h,result[b])
            if va+vb < values[a]+values[b]-1e-12:
                values[a],values[b]=va,vb;accepted+=1
            else:result[a][ia],result[b][ib]=result[b][ib],result[a][ia]
    after=pair_objective(energies,h,result)
    return result,{'pair_proxy_before':before,'pair_proxy_after':after,'accepted':accepted,
                   'proxy':'Sum of independent undamped pair residuals, not full-layer LS'}
