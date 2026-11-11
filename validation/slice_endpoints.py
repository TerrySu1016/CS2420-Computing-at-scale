"""Restore a SliceGPT checkpoint with the pinned upstream topology routine."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'validation/vendor/slicegpt/src'))
import torch
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from slicegpt.layernorm_fusion import replace_layers,fuse_modules
from slicegpt.model_adapter import SlicingConfig
from slicegpt.rotate import slice_rotated_model


@torch.no_grad()
def restore_slice_state(model,state,dimension):
    # This follows hf_utils.load_sliced_model's topology construction, but
    # accepts an already instantiated local model and immutable state object.
    device=next(model.parameters()).device;dtype=next(model.parameters()).dtype
    model.cpu();model.config.torch_dtype=dtype
    adapter=OPTModelAdapter(model);replace_layers(adapter);fuse_modules(adapter)
    hidden=adapter.hidden_size
    for block in model.model.decoder.layers:
        block.attn_shortcut_Q=torch.nn.Parameter(torch.zeros(hidden,hidden,dtype=dtype))
        block.mlp_shortcut_Q=torch.nn.Parameter(torch.zeros(hidden,hidden,dtype=dtype))
    adapter.slicing_conf=SlicingConfig(const_dimension=dimension)
    slice_rotated_model(adapter)
    model.load_state_dict(state,strict=True);model.to(device).eval()
    return adapter
