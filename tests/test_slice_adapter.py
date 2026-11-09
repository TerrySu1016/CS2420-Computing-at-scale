from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'validation/vendor/slicegpt/src'))

import torch
from transformers import OPTConfig, OPTForCausalLM
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from slicegpt.config import config
from slicegpt.layernorm_fusion import fuse_modules, replace_layers
from slicegpt.rotate import rotate_and_slice
from slicegpt.slicing_scheduler import ConstSlicingScheduler


@torch.no_grad()
def test_slice_fusion_and_full_dimension_rotation_preserve_function():
    torch.set_num_threads(2)
    torch.manual_seed(41)
    config.device = torch.device('cpu')
    cfg = OPTConfig(vocab_size=64, hidden_size=32, word_embed_proj_dim=32,
                    ffn_dim=64, num_hidden_layers=2, num_attention_heads=4,
                    max_position_embeddings=32, dropout=0, attention_dropout=0)
    cfg._attn_implementation = 'eager'
    cfg.torch_dtype = torch.float32
    model = OPTForCausalLM(cfg).eval()
    ids = torch.randint(3, 64, (2, 16))
    batch = {'input_ids': ids, 'attention_mask': torch.ones_like(ids)}
    original = model(**batch).logits.clone()
    adapter = OPTModelAdapter(model)
    replace_layers(adapter)
    fuse_modules(adapter)
    fused = model(**batch).logits
    torch.testing.assert_close(fused, original, rtol=1e-4, atol=2e-6)
    rotate_and_slice(adapter, [batch], ConstSlicingScheduler(32), final_orientation='pca')
    rotated = model(**batch).logits
    torch.testing.assert_close(rotated, original, rtol=1e-4, atol=2e-6)
