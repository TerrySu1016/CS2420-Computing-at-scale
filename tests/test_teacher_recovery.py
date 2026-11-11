import copy
import torch
from transformers import OPTConfig, OPTForCausalLM
from validation.teacher_recovery_ops import disable_dropout, teacher_kl


def test_actual_opt_no_dropout_teacher_recovery_and_frozen_teacher():
    torch.set_num_threads(2); torch.manual_seed(77)
    config = OPTConfig(vocab_size=43, hidden_size=16, ffn_dim=32, num_hidden_layers=2,
                       num_attention_heads=4, word_embed_proj_dim=16, max_position_embeddings=32,
                       dropout=.4, attention_dropout=.3, layerdrop=.2, use_cache=False)
    student = OPTForCausalLM(config).train(); teacher = copy.deepcopy(student).eval()
    for p in teacher.parameters(): p.requires_grad_(False)
    disable_dropout(student)
    student.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    inputs = torch.randint(0,43,(2,16))
    first = student(inputs).logits; second = student(inputs).logits
    assert torch.equal(first,second)
    with torch.no_grad(): target = teacher(inputs).logits
    assert abs(float(teacher_kl(first,target))) < 1e-7
    with torch.no_grad(): student.model.decoder.layers[0].fc2.weight[:,::2] = 0
    output = student(inputs).logits
    loss = teacher_kl(output,target); loss.backward()
    assert loss > 0 and torch.isfinite(loss)
    grad = student.model.decoder.layers[0].fc2.weight.grad
    assert grad is not None and torch.count_nonzero(grad) > 0
    assert all(p.grad is None for p in teacher.parameters())
