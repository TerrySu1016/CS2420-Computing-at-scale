import torch
from validation.context_recovery_ops import prediction_positions,aligned_teacher_kl

def test_same_targets_under_long_and_short_views():
    tokens=torch.arange(2*2048).reshape(2,2048)
    long=tokens[:,prediction_positions(2048)+1].reshape(-1)
    short=tokens.reshape(8,512)[:,1:].reshape(-1)
    assert torch.equal(long,short) and len(long)==4088

def test_chunked_teacher_objective_and_gradient():
    generator=torch.Generator().manual_seed(242131)
    for length in [512,2048]:
        teacher=torch.randn(1,length,13,generator=generator)
        student=torch.randn(1,length,13,generator=generator,requires_grad=True)
        pos=prediction_positions(length)
        reference=torch.nn.functional.kl_div(student[:,pos].log_softmax(-1),
            teacher[:,pos].log_softmax(-1),reduction='sum',log_target=True)/len(pos)
        reference_grad=torch.autograd.grad(reference,student)[0]
        loss=aligned_teacher_kl(student,teacher,chunk_tokens=127)
        gradient=torch.autograd.grad(loss,student)[0]
        torch.testing.assert_close(loss,reference,rtol=2e-6,atol=1e-7)
        torch.testing.assert_close(gradient,reference_grad,rtol=2e-6,atol=1e-8)
        excluded=torch.ones(length,dtype=torch.bool);excluded[pos]=False
        assert torch.all(gradient[:,excluded]==0)
