import numpy as np
import torch
from ccpack.mway import partial_mway
from ccpack.moderate import partial_pairs
from ccpack.core import pack
from ccpack.torch_methods import ria_groups

def test_partial_groups_preserve_partition_budget_and_execution():
    torch.set_num_threads(2);g=torch.Generator().manual_seed(85)
    w=torch.randn(7,32,generator=g);score=w.abs()
    for alpha in [2,4,8]:
        partition=torch.randperm(32,generator=g).reshape(-1,alpha).tolist()
        for count in [32,31,27,24,19,16]:
            groups,keep=partial_mway(score,partition,count)
            assert sorted(c for group in groups for c in group)==list(range(32))
            assert max(map(len,groups))<=alpha and len(groups)==count
            for group in groups:assert torch.all(keep[:,group].sum(1)==1)
            if alpha==2:
                other,mask=partial_pairs(score,partition,count);assert groups==other and torch.equal(keep,mask)
            masked=(w*keep).numpy();packed,_=pack(masked,groups,allowed=keep.numpy())
            x=np.random.default_rng(1).normal(size=(32,4)).astype('float32')
            np.testing.assert_allclose(packed.matmul(x),masked@x,atol=2e-6,rtol=2e-6)

def test_official_reallocation_component_accepts_one_of_four_and_eight():
    torch.set_num_threads(2);g=torch.Generator().manual_seed(86)
    score=torch.rand(7,32,generator=g)
    for alpha in [4,8]:
        groups,keep=ria_groups(score,alpha,fast=False,lsa=True)
        assert sorted(c for group in groups for c in group)==list(range(32))
        assert torch.all(keep.sum(1)==32//alpha)
        for group in groups:assert torch.all(keep[:,group].sum(1)==1)
