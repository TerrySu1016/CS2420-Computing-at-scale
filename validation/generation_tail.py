"""Compute only the final prefill query while preserving the complete KV cache."""
import torch


def final_query_block(block,hidden_states,attention_mask=None,use_cache=True):
    if block.training:raise ValueError('Inference-only final-query optimization')
    attention=block.self_attn;batch,length,_=hidden_states.shape
    residual=hidden_states[:,-1:]
    normalized=block.self_attn_layer_norm(hidden_states) if block.do_layer_norm_before else hidden_states
    def heads(x):return x.view(batch,-1,attention.num_heads,attention.head_dim).transpose(1,2).contiguous()
    query=heads(attention.q_proj(normalized[:,-1:])*attention.scaling)
    key=heads(attention.k_proj(normalized));value=heads(attention.v_proj(normalized))
    scores=torch.matmul(query,key.transpose(-1,-2))
    if attention_mask is not None:
        assert attention_mask.shape==(batch,1,length,length)
        scores=scores+attention_mask[:,:,-1:]
        scores=torch.maximum(scores,torch.tensor(torch.finfo(scores.dtype).min,device=scores.device))
    probability=torch.softmax(scores.float(),dim=-1).to(query.dtype)
    result=torch.matmul(probability,value).transpose(1,2).reshape(batch,1,-1)
    result=attention.out_proj(result)
    shortcut=getattr(block,'attn_shortcut_Q',None)
    result=result+(residual@shortcut if shortcut is not None else residual)
    if not block.do_layer_norm_before:result=block.self_attn_layer_norm(result)
    residual=result
    mlp_input=block.final_layer_norm(result) if block.do_layer_norm_before else result
    result=block.fc2(block.activation_fn(block.fc1(mlp_input)))
    shortcut=getattr(block,'mlp_shortcut_Q',None)
    result=result+(residual@shortcut if shortcut is not None else residual)
    if not block.do_layer_norm_before:result=block.final_layer_norm(result)
    return (result,(key,value)) if use_cache else (result,)
