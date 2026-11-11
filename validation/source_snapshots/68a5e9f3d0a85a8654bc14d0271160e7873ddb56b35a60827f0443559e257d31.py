"""Restore compact decoder endpoints while preserving original frozen assets."""
import torch
from torch import nn


@torch.no_grad()
def restore_decoder_state(model,state):
    prefix='model.decoder.layers.'
    if not state or any(not name.startswith(prefix) for name in state):
        raise ValueError('Expected a decoder-block-only state dictionary')
    for i,block in enumerate(model.model.decoder.layers):
        for name,module in list(block.named_modules()):
            if not isinstance(module,nn.Linear):continue
            key=f'{prefix}{i}.{name}.weight'
            if key not in state:raise ValueError('Missing decoder linear weight: '+key)
            target=state[key]
            if target.shape!=module.weight.shape:
                parent,_,attribute=name.rpartition('.')
                new=nn.Linear(target.shape[1],target.shape[0],bias=module.bias is not None,
                              device=module.weight.device,dtype=module.weight.dtype)
                setattr(block.get_submodule(parent),attribute,new)
        attention=block.self_attn
        output=attention.q_proj.out_features
        assert output==attention.k_proj.out_features==attention.v_proj.out_features
        assert output%attention.head_dim==0 and attention.out_proj.in_features==output
        attention.num_heads=output//attention.head_dim;attention.embed_dim=output
        assert block.fc1.out_features==block.fc2.in_features
    incompatible=model.load_state_dict(state,strict=False)
    assert not incompatible.unexpected_keys
    assert all(not name.startswith(prefix) for name in incompatible.missing_keys)
    return {'heads_per_block':[b.self_attn.num_heads for b in model.model.decoder.layers],
            'ffn_widths':[b.fc1.out_features for b in model.model.decoder.layers]}
