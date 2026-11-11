"""Final-query pruning must preserve logits and all keys/values for later decode."""
import copy,types
import numpy as np
import pytest
import torch
from transformers import OPTConfig,OPTForCausalLM
from ccpack.attention_compaction import compact_opt_heads
from validation.generation_tail import final_query_block


@pytest.mark.parametrize('kind',['preln','postln','heads','slice'])
def test_final_query_preserves_prefill_and_next_decode(kind):
    torch.set_num_threads(1);torch.manual_seed(242137);np.random.seed(242137)
    cfg=OPTConfig(vocab_size=41,hidden_size=32,ffn_dim=64,num_hidden_layers=2,
        num_attention_heads=4,max_position_embeddings=64,dropout=0.,attention_dropout=0.,
        do_layer_norm_before=kind!='postln')
    expected=OPTForCausalLM(cfg).eval();expected.config.torch_dtype=torch.float32
    if kind=='heads':
        for block in expected.model.decoder.layers:compact_opt_heads(block.self_attn,[3,1])
    if kind=='slice':
        from validation.slice_endpoints import restore_slice_state
        from slicegpt.adapters.opt_adapter import OPTModelAdapter
        from slicegpt.layernorm_fusion import replace_layers,fuse_modules
        from slicegpt.rotate import rotate_and_slice
        from slicegpt.slicing_scheduler import ConstSlicingScheduler
        from slicegpt.config import config
        adapter=OPTModelAdapter(expected);config.device=torch.device('cpu')
        replace_layers(adapter);fuse_modules(adapter)
        data=[{'input_ids':torch.randint(3,41,(2,12)),'attention_mask':torch.ones(2,12,dtype=torch.long)} for _ in range(2)]
        rotate_and_slice(adapter,data,ConstSlicingScheduler(16),final_orientation='random')
    actual=copy.deepcopy(expected);block=actual.model.decoder.layers[-1];original=block.forward
    def forward(self,hidden_states,attention_mask=None,layer_head_mask=None,past_key_value=None,output_attentions=False,use_cache=False):
        assert layer_head_mask is None and not output_attentions
        if past_key_value is not None:
            return original(hidden_states,attention_mask=attention_mask,past_key_value=past_key_value,use_cache=use_cache)
        return final_query_block(self,hidden_states,attention_mask,use_cache)
    block.forward=types.MethodType(forward,block)
    tokens=torch.randint(3,41,(2,9));mask=torch.ones_like(tokens);mask[1,:2]=0
    with torch.no_grad():
        a=expected(tokens,attention_mask=mask,use_cache=True)
        b=actual(tokens,attention_mask=mask,use_cache=True)
        assert b.logits.shape[1]==1
        torch.testing.assert_close(a.logits[:,-1:],b.logits,atol=3e-7,rtol=3e-5)
        for old,new in zip(a.past_key_values,b.past_key_values):
            for x,y in zip(old,new):torch.testing.assert_close(x,y,atol=0,rtol=0)
        next_token=torch.randint(3,41,(2,1));mask=torch.cat([mask,torch.ones(2,1,dtype=mask.dtype)],dim=1)
        a=expected(next_token,attention_mask=mask,past_key_values=a.past_key_values,use_cache=True)
        b=actual(next_token,attention_mask=mask,past_key_values=b.past_key_values,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=3e-7,rtol=3e-5)
