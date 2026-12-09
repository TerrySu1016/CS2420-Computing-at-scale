import copy,sys
from pathlib import Path
import numpy as np
import torch
from transformers import OPTConfig,OPTForCausalLM
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'validation/vendor/slicegpt/src'))
from slicegpt.adapters.opt_adapter import OPTModelAdapter
from slicegpt.layernorm_fusion import replace_layers,fuse_modules
from slicegpt.rotate import rotate_and_slice
from slicegpt.slicing_scheduler import ConstSlicingScheduler
from slicegpt.config import config
from validation.slice_endpoints import restore_slice_state


def test_sliced_endpoint_matches_forward_and_cached_decode():
    torch.set_num_threads(1);torch.manual_seed(242119);np.random.seed(242119)
    cfg=OPTConfig(vocab_size=41,hidden_size=32,ffn_dim=64,num_hidden_layers=2,
                  num_attention_heads=4,max_position_embeddings=64,dropout=0.,attention_dropout=0.)
    original=OPTForCausalLM(cfg).eval();original.config.torch_dtype=torch.float32
    expected=copy.deepcopy(original);adapter=OPTModelAdapter(expected)
    config.device=torch.device('cpu');replace_layers(adapter);fuse_modules(adapter)
    data=[{'input_ids':torch.randint(3,41,(2,12)),'attention_mask':torch.ones(2,12,dtype=torch.long)} for _ in range(2)]
    rotate_and_slice(adapter,data,ConstSlicingScheduler(16),final_orientation='random')
    state={n:v.detach().clone() for n,v in expected.state_dict().items()}
    actual=copy.deepcopy(original);restore_slice_state(actual,state,16)
    tokens=torch.randint(3,41,(1,9))
    with torch.no_grad():
        a=expected(tokens,use_cache=True);b=actual(tokens,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)
        tail=torch.randint(3,41,(1,1))
        a=expected(tail,past_key_values=a.past_key_values,use_cache=True)
        b=actual(tail,past_key_values=b.past_key_values,use_cache=True)
        torch.testing.assert_close(a.logits,b.logits,atol=0,rtol=0)
