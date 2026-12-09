"""CPU-only compatibility check of the pinned SliceGPT OPT adapter."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'validation/vendor/slicegpt/src'))
import torch
from transformers import OPTConfig, OPTForCausalLM
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

torch.set_num_threads(2)
destination = ROOT / 'validation/results/slicegpt_opt350_support.json'
assert not destination.exists()
config_path = ROOT / '.cache/proposalc/opt-350m/config.json'
config = OPTConfig.from_pretrained(config_path.parent, local_files_only=True)
assert config.do_layer_norm_before is False
config.hidden_size = 32
config.word_embed_proj_dim = 16
config.ffn_dim = 64
config.num_hidden_layers = 1
config.num_attention_heads = 4
config.max_position_embeddings = 16
config.vocab_size = 101
config._attn_implementation = 'eager'
config.torch_dtype = torch.float32
model = OPTForCausalLM(config).eval()
adapter = OPTModelAdapter(model)
converted = adapter.convert_layer_to_compressed(model.model.decoder.layers[0], layer_idx=0).eval()
converted.attn_shortcut_Q = None
converted.mlp_shortcut_Q = None
record = {'status': 'audited', 'new_quality_evaluations': 0, 'gpu_used': False,
          'model_config_sha256': digest(config_path), 'probe': 'Tiny random CPU OPT retaining post-LN and unequal embedding dimensions',
          'pinned_revision': json.loads((ROOT / 'validation/slice_revision.json').read_text())['revision'],
          'source_sha256': snapshot([Path(__file__), ROOT / 'validation/vendor/slicegpt/src/slicegpt/adapters/opt_adapter.py'])}
with torch.no_grad():
    assert torch.isfinite(model(torch.tensor([[3, 4, 5, 6]]), use_cache=False).logits).all()
    try:
        converted(torch.randn(1, 4, 32))
    except NotImplementedError as exc:
        record['converted_forward'] = {'supported': False, 'exception': type(exc).__name__, 'message': str(exc)}
    else:
        raise AssertionError('Expected explicit pinned-adapter post-LN limitation')
try:
    adapter.get_pre_head_layernorm()
except AssertionError:
    record['pre_head_layernorm_accessor'] = {'supported': False, 'reason': 'Post-LN OPT has no final pre-head layer norm'}
else:
    raise AssertionError('Expected pinned pre-head assumption')
record['scope'] = 'Pinned 2024 implementation limitation, not a mathematical impossibility or a quality result for SliceGPT.'
destination.write_text(json.dumps(record, indent=2) + '\n')
print('PINNED SLICE OPT350 SUPPORT', record['converted_forward'], flush=True)
