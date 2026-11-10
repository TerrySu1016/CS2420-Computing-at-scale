"""Actual OPT checkpoint/optimizer integration with frozen embeddings and masks."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTConfig,OPTForCausalLM

torch.set_num_threads(2);torch.manual_seed(242066)
config=OPTConfig(vocab_size=64,hidden_size=16,ffn_dim=32,num_hidden_layers=2,
                 num_attention_heads=4,word_embed_proj_dim=16,max_position_embeddings=32,
                 dropout=0.,attention_dropout=0.,use_cache=False)
model=OPTForCausalLM(config).train();params=dict(model.named_parameters())
for p in model.parameters():p.requires_grad_(False)
masks={};hooks=[]
for name,p in params.items():
    if '.layers.' in name and name.endswith('.weight') and p.ndim==2:
        mask=torch.ones_like(p,dtype=torch.bool);mask[:,::3]=False
        with torch.no_grad():p.mul_(mask)
        masks[name]=mask;p.requires_grad_(True)
        hooks.append(p.register_hook(lambda g,mask=mask:g*mask))
before={n:p.detach().clone() for n,p in params.items()}
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
optimizer=torch.optim.AdamW([params[n] for n in masks],lr=1e-3,weight_decay=0,foreach=False)
tokens=torch.randint(3,64,(2,16));loss=model(tokens,labels=tokens,use_cache=False).loss;loss.backward()
assert torch.isfinite(loss)
assert all(params[n].grad is not None for n in masks)
assert all(torch.all(params[n].grad[~m]==0) for n,m in masks.items())
optimizer.step()
with torch.no_grad():
    for n,m in masks.items():params[n].mul_(m)
assert all(torch.all(params[n][~m]==0) for n,m in masks.items())
assert all(torch.equal(p,before[n]) for n,p in params.items() if n not in masks)
assert any(not torch.equal(params[n],before[n]) for n in masks)
report={'passed':True,'all_trainable_weights_received_gradients':True,'masked_gradients_and_weights_zero':True,
        'frozen_parameters_unchanged':True,'retained_weights_updated':True,'precision':'CPU FP32 integration; AMP full-model results checked separately'}
(ROOT/'validation/results/recovery_invariants.json').write_text(json.dumps(report,indent=2));print(report)
