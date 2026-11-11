import copy
import pytest
import torch
from transformers import OPTConfig,OPTForCausalLM
from validation.packed_endpoints import restore_packed_linears


@pytest.mark.parametrize('preln,embedding',[(True,32),(False,16)])
def test_packed_restore_preserves_logits_cache_and_frozen_parameters(preln,embedding):
    torch.set_num_threads(1);torch.manual_seed(242138)
    cfg=OPTConfig(vocab_size=41,hidden_size=32,word_embed_proj_dim=embedding,
        ffn_dim=64,num_hidden_layers=2,num_attention_heads=4,max_position_embeddings=32,
        dropout=0.,attention_dropout=0.,do_layer_norm_before=preln)
    base=OPTForCausalLM(cfg).eval();expected=copy.deepcopy(base);actual=copy.deepcopy(base);saved={}
    for i,b in enumerate(expected.model.decoder.layers):
        w=b.fc2.weight.detach();groups=[[j,j+1] for j in range(0,64,2)]
        chosen=torch.randint(0,2,(32,32));mask=torch.zeros_like(w,dtype=torch.bool)
        mask.scatter_(1,2*torch.arange(32)[None]+chosen,True)
        updated=w*mask
        with torch.no_grad():b.fc2.weight.copy_(updated)
        saved[f'{i}.fc2']={'weights':updated.clone(),'keep':mask,'groups':groups,'rotated':None}
    audit=restore_packed_linears(actual,saved);assert len(audit)==2
    changed={'model.decoder.layers.'+key+'.weight' for key in saved}
    for key,p in actual.state_dict().items():
        if key not in changed:torch.testing.assert_close(p,base.state_dict()[key],atol=0,rtol=0)
    ids=torch.randint(0,41,(2,9))
    with torch.no_grad():
        a=expected(ids,use_cache=True);b=actual(ids,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)
        for old,new in zip(a.past_key_values,b.past_key_values):
            for x,y in zip(old,new):torch.testing.assert_close(x,y,atol=0,rtol=0)
        a=expected(ids[:,:1],past_key_values=a.past_key_values,use_cache=True)
        b=actual(ids[:,:1],past_key_values=b.past_key_values,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)


def test_invalid_group_support_is_rejected():
    cfg=OPTConfig(vocab_size=11,hidden_size=8,ffn_dim=16,num_hidden_layers=1,num_attention_heads=2)
    model=OPTForCausalLM(cfg).eval();w=model.model.decoder.layers[0].fc2.weight.detach().clone()
    item={'weights':w,'keep':torch.ones_like(w,dtype=torch.bool),'groups':[[j,j+1] for j in range(0,16,2)],'rotated':None}
    with pytest.raises(ValueError,match='One survivor'):
        restore_packed_linears(model,{'0.fc2':item})
