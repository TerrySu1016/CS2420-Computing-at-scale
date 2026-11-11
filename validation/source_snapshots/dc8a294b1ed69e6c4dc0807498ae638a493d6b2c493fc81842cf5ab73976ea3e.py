"""Graph-consistent OPT head removal, an established structural baseline axis."""
import torch
from torch import nn


@torch.no_grad()
def compact_opt_heads(attention, kept_heads, compensated_out_weight=None):
    """Remove the same heads in Q/K/V and the consumer's corresponding inputs.

    `compensated_out_weight`, when supplied, has the ORIGINAL output-projection
    shape and is already zero on deleted input columns. The caller supplies
    its independently checked LS result; this function only changes the graph.
    """
    kept_heads = torch.as_tensor(kept_heads, dtype=torch.long, device=attention.q_proj.weight.device)
    old_heads, width = attention.num_heads, attention.head_dim
    if len(kept_heads) == 0 or len(torch.unique(kept_heads)) != len(kept_heads):
        raise ValueError('Need a nonempty set of distinct heads')
    if int(kept_heads.min()) < 0 or int(kept_heads.max()) >= old_heads:
        raise ValueError('Head index outside the original attention module')
    columns = (kept_heads[:,None]*width+torch.arange(width,device=kept_heads.device)).flatten()
    for name in ['q_proj','k_proj','v_proj']:
        old = getattr(attention,name)
        new = nn.Linear(old.in_features,len(columns),bias=old.bias is not None,device=old.weight.device,dtype=old.weight.dtype)
        new.weight.copy_(old.weight[columns])
        if old.bias is not None: new.bias.copy_(old.bias[columns])
        setattr(attention,name,new)
    old = attention.out_proj
    source = old.weight if compensated_out_weight is None else compensated_out_weight
    if source.shape != old.weight.shape: raise ValueError('Expected original consumer shape')
    new = nn.Linear(len(columns),old.out_features,bias=old.bias is not None,device=old.weight.device,dtype=old.weight.dtype)
    new.weight.copy_(source[:,columns])
    if old.bias is not None: new.bias.copy_(old.bias)
    attention.out_proj = new
    attention.num_heads = len(kept_heads)
    attention.embed_dim = len(columns)
    # head_dim and the 1/sqrt(head_dim) scaling must remain unchanged.
    assert attention.head_dim == width and attention.q_proj.in_features == old.out_features
    return columns
