"""Cover post-LN/unequal embeddings and layer-dependent compact head counts."""
import copy
import torch
from transformers import OPTConfig, OPTForCausalLM
from ccpack.attention_compaction import compact_opt_heads
from validation.recovery_endpoints import restore_decoder_state


def test_nonuniform_postln_endpoint_restores_full_and_incremental_outputs():
    torch.set_num_threads(2)
    torch.manual_seed(242141)
    config = OPTConfig(vocab_size=71, hidden_size=128, word_embed_proj_dim=64,
        ffn_dim=256, num_hidden_layers=3, num_attention_heads=4,
        max_position_embeddings=64, dropout=0., attention_dropout=0.,
        do_layer_norm_before=False)
    base = OPTForCausalLM(config).eval()
    source = copy.deepcopy(base)
    choices = [([3, 1], 160), ([2], 192), ([0, 2, 3], 128)]
    with torch.no_grad():
        for block, (heads, width) in zip(source.model.decoder.layers, choices):
            compact_opt_heads(block.self_attn, heads)
            block.fc1.weight = torch.nn.Parameter(block.fc1.weight[:width].clone())
            block.fc1.bias = torch.nn.Parameter(block.fc1.bias[:width].clone())
            block.fc1.out_features = width
            block.fc2.weight = torch.nn.Parameter(block.fc2.weight[:, :width].clone())
            block.fc2.in_features = width
    state = {name: tensor.clone() for name, tensor in source.state_dict().items()
             if name.startswith('model.decoder.layers.')}
    restored = copy.deepcopy(base)
    audit = restore_decoder_state(restored, state)
    assert audit == {'heads_per_block': [2, 1, 3], 'ffn_widths': [160, 192, 128]}
    ids = torch.randint(3, config.vocab_size, (2, 13))
    with torch.no_grad():
        full = source(ids, use_cache=True)
        actual = restored(ids, use_cache=True)
        torch.testing.assert_close(actual.logits, full.logits, atol=0, rtol=0)
        for count, (key, value) in zip([2, 1, 3], actual.past_key_values):
            assert key.shape == value.shape == (2, count, 13, 32)
        prefix = restored(ids[:, :9], use_cache=True)
        incremental = restored(ids[:, 9:], past_key_values=prefix.past_key_values, use_cache=True)
        torch.testing.assert_close(incremental.logits, full.logits[:, 9:], atol=2e-6, rtol=2e-5)
        for expected, actual in zip(full.past_key_values, incremental.past_key_values):
            for a, b in zip(expected, actual):
                torch.testing.assert_close(a, b, atol=2e-6, rtol=2e-5)
