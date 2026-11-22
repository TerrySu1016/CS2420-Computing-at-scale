import copy
import numpy as np
import pytest
import torch
from transformers import OPTConfig, OPTForCausalLM
from cluster.gcp.collision_scale import NAMES, METHODS, block_moments, initial_hidden, summarize


@torch.no_grad()
def test_capture_and_block_moments_match_direct_dense_hooks():
    torch.manual_seed(551)
    model = OPTForCausalLM(OPTConfig(vocab_size=64, hidden_size=16, ffn_dim=32,
        num_hidden_layers=2, num_attention_heads=2, max_position_embeddings=32,
        dropout=0, attention_dropout=0)).eval()
    tokens = torch.randint(0, 64, (3, 12))
    direct = {}
    handles = []
    for index, block in enumerate(model.model.decoder.layers):
        for name in NAMES:
            def hook(module, args, key=(index, name)):
                x = args[0].reshape(-1, module.in_features).float()
                direct[key] = direct.get(key, torch.zeros(module.in_features, module.in_features)) + x.T @ x
            handles.append(block.get_submodule(name).register_forward_pre_hook(hook))
    for token in tokens:
        model(token[None])
    for handle in handles:
        handle.remove()
    hidden, kwargs = initial_hidden(model, tokens)
    for index, block in enumerate(model.model.decoder.layers):
        moments, counts = block_moments(block, hidden, kwargs)
        for name in NAMES:
            assert counts[name] == tokens.numel()
            torch.testing.assert_close(moments[name], direct[index, name] / tokens.numel(), rtol=1e-6, atol=1e-7)
        hidden = [block(x, **kwargs)[0] for x in hidden]


def test_gate_requires_all_methods_both_datasets_and_quality():
    means = dict(dense=3., int8_rtn=3.001, sparsegpt_2of4=3.4, coded4=3.08, coded_budget2=3.15)
    records = {m: {'status': 'completed', 'evaluation': {
        d: {'window_nll': [means[m]] * 32} for d in ('wikitext_validation', 'c4_development')}} for m in METHODS}
    assert summarize(records)['full_code_software_gate_passed']
    bad = copy.deepcopy(records)
    bad['coded4']['evaluation']['c4_development']['window_nll'] = [3.3] * 32
    assert not summarize(bad)['full_code_software_gate_passed']
    del bad['int8_rtn']
    with pytest.raises(ValueError):
        summarize(bad)
