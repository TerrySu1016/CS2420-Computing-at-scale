import torch
from ccpack.pair_lsa import pair_scores,ria_pair_groups

def test_pair_cost_and_partition():
    torch.manual_seed(292)
    score=torch.rand(19,24)
    matrix=pair_scores(score[:,:12],score[:,12:],batch=5)
    direct=torch.stack([torch.stack([torch.maximum(score[:,i],score[:,12+j]).sum() for j in range(12)]) for i in range(12)])
    torch.testing.assert_close(matrix,direct)
    groups,d=ria_pair_groups(score,batch=5,return_diagnostics=True)
    assert sorted(x for pair in groups for x in pair)==list(range(24))
    assert d['rounds'][0]['retained_score']>=d['initial_retained_score']-1e-4
    assert d['rounds'][1]['retained_score']>=d['rounds'][0]['retained_score']-1e-4
