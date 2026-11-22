import pytest
import torch
from cluster.gcp.audit_chain_encoding import audit


@pytest.mark.parametrize('dtype',[torch.float16,torch.bfloat16])
def test_noncontiguous_real_format_and_all_four_deletions(dtype):
    # Explicit masks independently list each possible retained triple.
    groups=torch.tensor([[0,3,6,7],[1,2,4,5]])
    keep=torch.tensor([[False,True,True,True],[True,False,True,True],
                       [True,True,False,True],[True,True,True,False]])
    mask=torch.zeros((4,8),dtype=torch.bool)
    mask[:,groups[:,0]]=keep[:,0,None]
    mask[:,groups[:,1]]=keep[:,1,None]
    mask[:,groups[:,2]]=keep[:,2,None]
    mask[:,groups[:,3]]=keep[:,3,None]
    weights=(torch.arange(32).reshape(4,8)-16).to(dtype)
    weights[~mask]=0
    result=audit(weights,mask,groups)
    assert result['deletion_histogram']==[2,2,2,2]
    assert result['metadata_bytes']==2
    assert result['packed_weight_bytes']==48
    mask[0,0]=True
    with pytest.raises(ValueError,match='exactly three'):
        audit(weights,mask,groups)
