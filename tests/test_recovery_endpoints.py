import copy
import torch
from transformers import OPTConfig,OPTForCausalLM
from ccpack.attention_compaction import compact_opt_heads
from validation.recovery_endpoints import restore_decoder_state


def test_restore_compact_head_and_ffn_endpoint_preserves_forward_and_cached_decode():
    torch.set_num_threads(2);torch.manual_seed(735)
    cfg=OPTConfig(vocab_size=51,hidden_size=32,ffn_dim=64,num_hidden_layers=2,
                  num_attention_heads=4,word_embed_proj_dim=32,max_position_embeddings=32,
                  dropout=0.,attention_dropout=0.)
    original=OPTForCausalLM(cfg).eval();source=copy.deepcopy(original)
    for block in source.model.decoder.layers:
        compact_opt_heads(block.self_attn,[3,1])
        with torch.no_grad():
            block.fc1.weight=torch.nn.Parameter(block.fc1.weight[:48].clone());block.fc1.bias=torch.nn.Parameter(block.fc1.bias[:48].clone())
            block.fc1.out_features=48
            block.fc2.weight=torch.nn.Parameter(block.fc2.weight[:,:48].clone());block.fc2.in_features=48
    state={n:t.clone() for n,t in source.state_dict().items() if n.startswith('model.decoder.layers.')}
    restored=copy.deepcopy(original);info=restore_decoder_state(restored,state)
    assert info=={'heads_per_block':[2,2],'ffn_widths':[48,48]}
    ids=torch.randint(0,51,(2,9))
    with torch.no_grad():
        a=source(ids,use_cache=True);b=restored(ids,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)
        extra=ids[:,:1]
        a=source(extra,past_key_values=a.past_key_values,use_cache=True)
        b=restored(extra,past_key_values=b.past_key_values,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)
