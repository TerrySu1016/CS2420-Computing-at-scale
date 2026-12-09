import torch
from ccpack.axis_cc import compress_axis
from ccpack.linear_combination import decode,inverse_metric

def test_inverse_metric_axis_control_can_improve_on_magnitude_selection():
    # Input b is predictable from singleton c; dropping b is cheaper even
    # though its weight magnitude is larger than a's.
    w=torch.tensor([[.5,.8,.1]])
    h=torch.tensor([[1.,0.,0.],[0.,1.,.95],[0.,.95,1.]])
    keep=torch.tensor([[False,True,True]])
    e,info,mask=compress_axis(w,h,[[0,1],[2]],keep)
    assert e['codes'].item()==0 and info['changed_axis_cells']==1
    assert torch.equal(mask,torch.tensor([[True,False,True]]))
    a,_=inverse_metric(h);retained=torch.tensor([0,2])
    expected=torch.zeros_like(w)
    expected[0,retained]=torch.linalg.solve(a[retained[:,None],retained[None,:]],(a@w[0])[retained])
    torch.testing.assert_close(decode(e),expected,rtol=2e-5,atol=1e-6)
