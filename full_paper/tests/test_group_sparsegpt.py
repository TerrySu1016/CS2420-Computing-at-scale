import sys
from pathlib import Path
import torch
from ccpack.group_sparsegpt import group_sparsegpt


def test_matches_pinned_sparsegpt_on_contiguous_pairs(monkeypatch):
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/'validation/vendor/sparsegpt'))
    from sparsegpt import SparseGPT
    monkeypatch.setattr(torch.cuda,'synchronize',lambda:None)
    torch.set_num_threads(2);g=torch.Generator().manual_seed(882)
    x=torch.randn(80,16,generator=g);h=x.T@x/len(x)
    layer=torch.nn.Linear(16,7,bias=False);w=torch.randn(7,16,generator=g)
    layer.weight.data.copy_(w)
    reference=SparseGPT(layer);reference.H=h.clone()
    reference.fasterprune(.5,prunen=1,prunem=2,blocksize=8,percdamp=.01)
    keep,actual=group_sparsegpt(w,h,[[i,i+1] for i in range(0,16,2)],blocksize=8)
    assert torch.equal(keep,layer.weight!=0)
    torch.testing.assert_close(actual,layer.weight,rtol=1e-5,atol=1e-6)
    mixed=[[0,3],[2],[1,5],[4],[6,7],[8],[9],[10,13],[12],[11],[14,15]]
    keep,actual=group_sparsegpt(w,h,mixed,blocksize=5)
    for group in mixed:assert torch.all(keep[:,group].sum(1)==1)
    assert torch.all(actual[~keep]==0)
