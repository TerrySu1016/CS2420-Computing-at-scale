import sys
from pathlib import Path
import pytest
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'validation/vendor/sparsegpt'))
from sparsegpt import SparseGPT
from ccpack.sparsegpt_mask_audit import audited_sparsegpt_class


@pytest.mark.skipif(not torch.cuda.is_available(), reason='Pinned kernel synchronizes CUDA')
def test_observer_preserves_kernel_and_captures_selected_numerical_zeros():
    torch.manual_seed(181)
    layer = torch.nn.Linear(16, 8, bias=False).cuda().half()
    layer.weight.data[0].zero_()
    x = torch.randn(80, 16, device='cuda')
    x[:, 3] = 0
    h = x.T @ x / len(x)
    outputs = []
    for cls in (SparseGPT, audited_sparsegpt_class()):
        clone = torch.nn.Linear(16, 8, bias=False).cuda().half()
        clone.weight.data.copy_(layer.weight)
        solver = cls(clone)
        solver.H = 2*h.clone()
        solver.fasterprune(.5, prunen=2, prunem=4, blocksize=8, percdamp=.01)
        outputs.append(clone.weight.detach().clone())
        if hasattr(solver, 'recorded_keep'):
            keep = solver.recorded_keep
            assert torch.all(keep.reshape(8, 4, 4).sum(-1) == 2)
            assert torch.all(clone.weight[~keep] == 0)
            assert int(keep[0].sum()) == 8 and int((clone.weight[0] != 0).sum()) == 0
    assert torch.equal(*outputs)
