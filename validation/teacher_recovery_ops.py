"""Explicit teacher-distribution objective and deterministic OPT training."""
import torch


def disable_dropout(model):
    for module in model.modules():
        if isinstance(module, torch.nn.Dropout):
            module.p = 0.
        for name in ('dropout', 'attention_dropout', 'activation_dropout', 'layerdrop'):
            if isinstance(getattr(module, name, None), (float, int)):
                setattr(module, name, 0.)
    for name in ('dropout', 'attention_dropout', 'activation_dropout', 'layerdrop'):
        if hasattr(model.config, name):
            setattr(model.config, name, 0.)


def teacher_kl(student_logits, teacher_logits):
    s = student_logits.float().reshape(-1, student_logits.shape[-1])
    t = teacher_logits.detach().float().reshape_as(s)
    return torch.nn.functional.kl_div(s.log_softmax(-1), t.log_softmax(-1),
                                      reduction='sum', log_target=True)/len(s)
