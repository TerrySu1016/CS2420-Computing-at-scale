"""CPU algebra check for a future moderate-deletion LS implementation.

This does not replace the frozen phase-3 solver or claim FP32 stability/speed.
Compare the inverse-Hessian constrained update with an independent augmented
rectangular least-squares oracle on full-rank and rank-deficient inputs.
"""
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
rng=np.random.default_rng(242031)
cases=[]
for n in [8,16,32]:
    for regime in ['full_rank','rank_deficient']:
        x=rng.normal(size=(128,n)) if regime=='full_rank' else rng.normal(size=(128,max(2,n//3)))@rng.normal(size=(max(2,n//3),n))
        x=x/np.sqrt(len(x));h=x.T@x;lam=.01*np.diag(h).mean()
        inverse=np.linalg.inv(h+lam*np.eye(n))
        for rho in [.5,.75,.875]:
            k=int(rho*n)
            for row in range(5):
                w=rng.normal(size=n);kept=np.sort(rng.choice(n,k,replace=False))
                removed=np.setdiff1d(np.arange(n),kept)
                update=inverse[:,removed]@np.linalg.solve(inverse[np.ix_(removed,removed)],w[removed])
                dual=w-update
                design=np.vstack([x[:,kept],np.sqrt(lam)*np.eye(k)])
                target=np.concatenate([x@w,np.sqrt(lam)*w[kept]])
                oracle=np.linalg.lstsq(design,target,rcond=None)[0]
                np.testing.assert_allclose(dual[kept],oracle,rtol=1e-10,atol=1e-10)
                np.testing.assert_allclose(dual[removed],0,atol=1e-10)
                cases.append({'n':n,'retained':k,'regime':regime,'row':row,
                              'max_coefficient_error':float(np.max(np.abs(dual[kept]-oracle))),
                              'max_removed_residual':float(np.max(np.abs(dual[removed])))})
result={'passed':True,'independent_row_cases':len(cases),'precision':'NumPy float64 on CPU',
        'max_coefficient_error':max(c['max_coefficient_error'] for c in cases),
        'scope':'Algebraic equivalence to anchored augmented LS only. No GPU implementation, conditioning study, speed claim, full-model outcome or new-algorithm claim.',
        'cases':cases}
(ROOT/'validation/results/dual_ls_identity.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='cases'}))
