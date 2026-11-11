"""Same exact chunked teacher KL, recomputing loss intermediates in backward."""
import torch
from torch.utils.checkpoint import checkpoint
from validation.context_recovery_ops import prediction_positions


def _chunk(student, teacher, selected):
    s = student.index_select(0, selected).float().log_softmax(-1)
    t = teacher.index_select(0, selected).float().log_softmax(-1)
    return torch.nn.functional.kl_div(s, t, reduction='sum', log_target=True)


def aligned_teacher_kl(student_logits, teacher_logits, chunk_tokens=128):
    if student_logits.shape != teacher_logits.shape or student_logits.ndim != 3:
        raise ValueError('Expected equal batch/context/vocabulary tensors')
    if chunk_tokens < 1:
        raise ValueError('Positive token chunk required')
    positions = prediction_positions(student_logits.shape[1], student_logits.device)
    indices = (positions[None, :] + torch.arange(student_logits.shape[0], device=positions.device)[:, None]
               * student_logits.shape[1]).reshape(-1)
    student = student_logits.reshape(-1, student_logits.shape[-1])
    teacher = teacher_logits.detach().reshape_as(student)
    loss = student.new_zeros((), dtype=torch.float32)
    for start in range(0, len(indices), chunk_tokens):
        selected = indices[start:start + chunk_tokens]
        if torch.is_grad_enabled() and student.requires_grad:
            value = checkpoint(_chunk, student, teacher, selected, use_reentrant=False)
        else:
            value = _chunk(student, teacher, selected)
        loss = loss + value
    return loss / len(indices)
