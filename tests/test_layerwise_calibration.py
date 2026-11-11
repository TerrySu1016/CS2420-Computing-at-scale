"""Direct whole-model hooks are an independent reference for layerwise capture."""
import pytest
import torch
from transformers import OPTConfig, OPTForCausalLM
from validation.layerwise_calibration import iter_opt_moments


@pytest.mark.parametrize('pre_norm,embed_dim', [(True, 32), (False, 16)])
def test_layerwise_moments_match_full_forward(pre_norm, embed_dim):
    torch.manual_seed(2420)
    model = OPTForCausalLM(OPTConfig(vocab_size=101, hidden_size=32, word_embed_proj_dim=embed_dim,
        ffn_dim=64, num_hidden_layers=3, num_attention_heads=4, max_position_embeddings=32,
        dropout=0., attention_dropout=0., do_layer_norm_before=pre_norm,
        _attn_implementation='eager')).eval()
    tokens = torch.randint(3, 101, (3, 16))
    weights = {name: value.clone() for name, value in model.state_dict().items()}
    seen = {}

    def hook(key):
        def record(module, args, output):
            x = args[0].detach().reshape(-1, args[0].shape[-1]).float()
            seen.setdefault(key, []).append(x)
        return record

    handles = [m.register_forward_hook(hook((i, name))) for i, block in enumerate(model.model.decoder.layers)
               for name, m in block.named_modules() if isinstance(m, torch.nn.Linear)]
    try:
        with torch.no_grad():
            logits_before = torch.cat([model(ids[None], use_cache=False).logits for ids in tokens])
    finally:
        for handle in handles:
            handle.remove()
    blocks = list(iter_opt_moments(model, tokens, device='cpu'))
    assert len(blocks) == 3
    for index, moments, counts in blocks:
        assert len(moments) == 6
        for name, observed in moments.items():
            x = torch.cat(seen[index, name])
            assert counts[name] == len(x) == tokens.numel()
            torch.testing.assert_close(observed, x.T @ x / len(x), rtol=2e-5, atol=2e-7)
    with torch.no_grad():
        logits_after = torch.cat([model(ids[None], use_cache=False).logits for ids in tokens])
    torch.testing.assert_close(logits_after, logits_before, rtol=0., atol=0.)
    for name, value in model.state_dict().items():
        torch.testing.assert_close(value, weights[name], rtol=0., atol=0.)
    assert all(not module._forward_hooks and not module._forward_pre_hooks for module in model.modules())
