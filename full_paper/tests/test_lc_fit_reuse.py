"""Cross-budget memoization must preserve the exact fitted layer and inputs."""
import json
import torch
from validation.lc_20261201.run import ROOT,sha,digest_tensor,prior_fits,reuse_fit


def test_exact_fit_reuse_requires_matching_data_mask_and_partition(tmp_path):
    config=dict(model='125m',method='lc',seed=0,points=41,refined=False,rho=.75)
    preparation={'kind':'fixture','moment_sha256':'same-dense-moments'}
    keep=torch.tensor([[True,False,True],[False,True,True]])
    e=dict(pairs=torch.tensor([[0,1]]),singles=torch.tensor([2]),
           coefficients=torch.tensor([[1.],[2.]]),input_features=3,output_features=2)
    ep=tmp_path/'endpoint.pt';torch.save({'0.fc2':e},ep)
    record=dict(config=config,status='completed',preparation=preparation,
                source_sha256={'ccpack/linear_combination.py':sha(ROOT/'ccpack/linear_combination.py')},
                endpoint_file=ep.name,endpoint_sha256=sha(ep),
                layers=[dict(key='0.fc2',packed_columns=2,mask_sha256=digest_tensor(keep),fit_seconds=8,search_seconds=1)])
    (tmp_path/'opt125m_lc_r0.75_s0_g41.json').write_text(json.dumps(record))
    priors,loaded=prior_fits(tmp_path,{**config,'rho':.875},preparation)
    assert len(priors)==1
    endpoint,details=reuse_fit(priors,loaded,'0.fc2',2,keep,[[0,1],[2]],tmp_path,'cpu')
    assert torch.equal(endpoint['coefficients'],e['coefficients'])
    assert details['fit_seconds']==0 and details['search_seconds']==0
    assert details['reused_identical_fit'] and details['reuse_endpoint_sha256']==sha(ep)
    assert reuse_fit(priors,loaded,'0.fc2',2,~keep,[[0,1],[2]],tmp_path,'cpu') is None
    assert not prior_fits(tmp_path,config,{**preparation,'moment_sha256':'different'})[0]
    assert not prior_fits(tmp_path,{**config,'seed':1},preparation)[0]
    assert not prior_fits(tmp_path,{**config,'refined':True},preparation)[0]

