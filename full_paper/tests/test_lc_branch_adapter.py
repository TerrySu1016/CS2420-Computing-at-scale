import torch
from ccpack.lc import combined_pairs,lc_shapes,lc_ls
from ccpack.linear_combination import LCLinear,decode
from validation.lc_branch_20261201.adapter import fit


def test_adapter_preserves_original_fit_and_representation():
    torch.manual_seed(19)
    x=torch.randn(200,16);h=x.T@x/len(x)
    w=torch.randn(12,16).half();groups=[[i,i+1] for i in range(0,12,2)]+[[i] for i in range(12,16)]
    dense,e,info=fit(w,h,groups)
    pairs=combined_pairs(groups);da,db,codes=lc_shapes(w,h,pairs)
    reference=lc_ls(w.double(),h,pairs,da,db).half()
    assert torch.equal(dense,reference)
    assert torch.equal(codes,e['codes'].long())
    assert info['mixed_cells']>0
    # Independent scalar-cell implementation with explicit FP16 stream rounding.
    probe=torch.randn(7,16).half()
    expected=probe[:,e['singles']].float()@e['singleton_weights'].float().T
    for j,(a,b) in enumerate(pairs):
        scaled=(probe[:,b].float()*e['slopes'][j].float()).half()
        streams=torch.stack([probe[:,a],probe[:,b],(probe[:,a].float()+scaled.float()).half(),
                             (probe[:,a].float()-scaled.float()).half()],1)
        for r in range(len(w)):
            expected[:,r]+=streams[:,int(codes[r,j])].float()*e['coefficients'][r,j].float()
    actual=LCLinear(e)(probe)
    torch.testing.assert_close(actual.float(),expected,atol=.008,rtol=.002)
    assert torch.isfinite(decode(e)).all()
