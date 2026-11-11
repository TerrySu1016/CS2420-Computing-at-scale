"""An independent masked-output oracle checks head topology and cache shapes."""
import copy
import torch
from transformers import OPTConfig, OPTForCausalLM
from ccpack.attention_compaction import compact_opt_heads


def test_pruned_opt_attention_matches_zeroed_dense_heads_including_cached_decode():
    torch.set_num_threads(2); torch.manual_seed(321)
    cfg=OPTConfig(vocab_size=67,hidden_size=32,ffn_dim=64,num_hidden_layers=2,
                  num_attention_heads=4,word_embed_proj_dim=32,max_position_embeddings=64,
                  dropout=0.,attention_dropout=0.,use_cache=True)
    dense=OPTForCausalLM(cfg).eval(); compact=copy.deepcopy(dense)
    retained=[3,1]
    for d,c in zip(dense.model.decoder.layers,compact.model.decoder.layers):
        with torch.no_grad():
            for head in [0,2]: d.self_attn.out_proj.weight[:,head*8:(head+1)*8]=0
        indices=compact_opt_heads(c.self_attn,retained)
        assert indices.tolist()==list(range(24,32))+list(range(8,16))
    tokens=torch.randint(0,67,(2,7))
    with torch.no_grad():
        a=dense(tokens,use_cache=True);b=compact(tokens,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=2e-7,rtol=2e-5)
        assert all(k.shape[1]==2 for k,v in b.past_key_values)
        next_token=torch.randint(0,67,(2,1))
        a=dense(next_token,past_key_values=a.past_key_values,use_cache=True)
        b=compact(next_token,past_key_values=b.past_key_values,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=2e-7,rtol=2e-5)
