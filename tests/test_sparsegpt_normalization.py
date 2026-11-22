import sys
from pathlib import Path
import torch
from ccpack.sparsegpt_mask_audit import audited_sparsegpt_class

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'validation/vendor/sparsegpt'))


def test_author_moment_sequence_normalization_and_dead_column_noninvariance():
    torch.manual_seed(311)
    layer=torch.nn.Linear(16,8,bias=False)
    x=torch.randn(3,32,16)
    x[:,:,3]=0
    solver=audited_sparsegpt_class()(layer)
    for sequence in x:solver.add_batch(sequence[None],None)
    flat=x.flatten(0,1)
    mean=flat.T@flat/len(flat)
    torch.testing.assert_close(solver.H,2*32*mean,rtol=1e-6,atol=1e-5)
    assert solver.nsamples==3
    def normalized_damping(scale):
        diagonal=scale*mean.diag()
        return .01*torch.where(diagonal==0,torch.ones_like(diagonal),diagonal).mean()/scale
    assert normalized_damping(2)>normalized_damping(64)
