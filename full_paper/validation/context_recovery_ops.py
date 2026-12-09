"""Matched prediction positions and memory-bounded exact teacher KL."""
import torch

def prediction_positions(length,device=None):
    if length not in (512,2048):raise ValueError('Only the declared context lengths are supported')
    positions=torch.arange(length-1,device=device)
    return positions[(positions+1)%512!=0]

def aligned_teacher_kl(student_logits,teacher_logits,chunk_tokens=128):
    if student_logits.shape!=teacher_logits.shape or student_logits.ndim!=3:
        raise ValueError('Expected equal batch/context/vocabulary tensors')
    if chunk_tokens<1:raise ValueError('Positive token chunk required')
    positions=prediction_positions(student_logits.shape[1],student_logits.device)
    indices=(positions[None,:]+torch.arange(student_logits.shape[0],device=positions.device)[:,None]*student_logits.shape[1]).reshape(-1)
    student=student_logits.reshape(-1,student_logits.shape[-1])
    teacher=teacher_logits.detach().reshape_as(student)
    loss=student.new_zeros((),dtype=torch.float32)
    for start in range(0,len(indices),chunk_tokens):
        selected=indices[start:start+chunk_tokens]
        s=student.index_select(0,selected).float().log_softmax(-1)
        t=teacher.index_select(0,selected).float().log_softmax(-1)
        loss=loss+torch.nn.functional.kl_div(s,t,reduction='sum',log_target=True)
    return loss/len(indices)
