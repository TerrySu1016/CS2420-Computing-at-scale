import torch
from validation.cpu_offloaded_adam import CPUOffloadedAdamW


def test_offloaded_standard_adam_matches_and_resumes():
    torch.manual_seed(242118)
    a=[torch.nn.Parameter(torch.randn(7,5)),torch.nn.Parameter(torch.randn(3))]
    b=[torch.nn.Parameter(p.detach().clone()) for p in a]
    off=CPUOffloadedAdamW(a,lr=.003,weight_decay=.02)
    ref=torch.optim.AdamW(b,lr=.003,weight_decay=.02,foreach=False)
    for step in range(6):
        lr=.001/(step+1)
        off.param_groups[0]['lr']=ref.param_groups[0]['lr']=lr
        for i,(p,q) in enumerate(zip(a,b)):
            gradient=torch.randn_like(p)
            p.grad=gradient.clone() if step!=2 or i!=1 else None
            q.grad=gradient.clone() if step!=2 or i!=1 else None
        off.step();ref.step()
        for p,q in zip(a,b):torch.testing.assert_close(p,q,atol=0,rtol=0)
        if step==3:
            state=off.state_dict();off=CPUOffloadedAdamW(a,lr=.003,weight_decay=.02);off.load_state_dict(state)
