import pytest
import torch
from validation.context_recovery_ops import aligned_teacher_kl as original
from validation.checkpointed_context_loss import aligned_teacher_kl as checkpointed


@pytest.mark.parametrize('length,batch,dtype', [(512, 2, torch.float32), (2048, 1, torch.float32), (2048, 1, torch.float16)])
def test_exact_loss_gradient_rng_and_excluded_positions(length, batch, dtype):
    torch.manual_seed(42)
    student = torch.randn(batch, length, 29, dtype=dtype)
    teacher = torch.randn_like(student)
    outcomes = []
    for function in [original, checkpointed]:
        x = student.clone().requires_grad_()
        rng = torch.get_rng_state().clone()
        value = function(x, teacher)
        value.backward()
        assert torch.equal(torch.get_rng_state(), rng)
        assert torch.all(x.grad[:, [i for i in [511, 1023, 1535, 2047] if i < length]] == 0)
        outcomes.append((value.detach(), x.grad))
    torch.testing.assert_close(outcomes[0][0], outcomes[1][0], rtol=0, atol=0)
    torch.testing.assert_close(outcomes[0][1], outcomes[1][1], rtol=0, atol=0)


def test_forward_retains_less_unique_tensor_storage():
    torch.manual_seed(7)
    base = torch.randn(1, 2048, 257, dtype=torch.float16)
    teacher = torch.randn_like(base)
    totals = []
    for function in [original, checkpointed]:
        retained = {}
        def save(tensor):
            storage = tensor.untyped_storage()
            retained[storage.data_ptr()] = storage.nbytes()
            return tensor
        x = base.clone().requires_grad_()
        with torch.autograd.graph.saved_tensors_hooks(save, lambda t: t):
            value = function(x, teacher)
        totals.append(sum(retained.values()))
        value.backward()
    # Two shared FP16 logit storages plus one 2044-element int64 index storage.
    # The excluded positions and common index storage make the ratio slightly
    # above 1/2 even though the dominant vocabulary storage is halved.
    expected = 2 * base.numel() * base.element_size() + 2044 * 8
    assert totals[1] == expected
    assert totals[1] < totals[0]
