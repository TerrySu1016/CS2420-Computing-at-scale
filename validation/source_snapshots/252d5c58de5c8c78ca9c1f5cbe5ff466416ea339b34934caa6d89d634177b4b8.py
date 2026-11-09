"""Layerwise dense calibration for OPT-350M with one block's moments on GPU."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor
from validation.prepare_phase3 import digest
from ccpack.torch_methods import ria_groups
from validation.provenance import snapshot
DEST=CACHE/'phase4_opt350'

class Captured(Exception):pass

@torch.no_grad()
def prepare(seed):
    out=DEST/f'seed{seed}';out.mkdir(parents=True,exist_ok=True)
    meta_path=out/'manifest.json'
    if meta_path.exists():
        meta=json.loads(meta_path.read_text())
        if meta.get('status')=='completed':
            assert all(digest(ROOT/r['moment_path'])==r['moment_sha256'] for r in meta['layers'])
            print('Cache complete',seed,flush=True);return
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-350m',use_fast=False,local_files_only=True)
    # OPT models share an identical vocabulary/merges; assert before shared token caches.
    for name in ['vocab.json','merges.txt']:
        assert digest(CACHE/'opt-350m'/name)==digest(CACHE/'opt-125m'/name)
    _,tokens,info=prepare_tokens(tokenizer,seed,128,2048)
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
    model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();started=time.perf_counter()
    inputs=torch.empty((len(tokens),2048,1024),dtype=torch.float16,device='cpu');saved={};counter=0
    def capture(module,args,kwargs):
        nonlocal counter
        inputs[counter].copy_(args[0][0].detach().cpu());counter+=1
        if not saved:saved.update({k:(v.detach().clone() if torch.is_tensor(v) else v) for k,v in kwargs.items()})
        raise Captured()
    handle=model.model.decoder.layers[0].register_forward_pre_hook(capture,with_kwargs=True)
    try:
        for ids in tokens:
            try:model.model(ids[None,:].to('cuda'),use_cache=False)
            except Captured:pass
    finally:handle.remove()
    assert counter==len(tokens)
    meta={'seed':seed,'model_revision':json.loads((ROOT/'validation/phase4_assets.json').read_text())['opt350m_revision'],
          'calibration_sha256':info['token_sha256'],'calibration_sequences':128,'seqlen':2048,
          'source_sha256':snapshot([Path(__file__),ROOT/'ccpack/torch_methods.py',ROOT/'validation/PHASE4_SECOND_MODEL_PROTOCOL.md']),'layers':[]}
    for i,block in enumerate(model.model.decoder.layers):
        hs={name:torch.zeros((m.in_features,m.in_features),device='cuda') for name,m in block.named_modules() if isinstance(m,torch.nn.Linear)}
        counts={k:0 for k in hs}
        def hook(name):
            def collect(module,args,result):
                x=args[0].reshape(-1,args[0].shape[-1]).float();hs[name].addmm_(x.T,x);counts[name]+=len(x)
            return collect
        handles=[block.get_submodule(name).register_forward_hook(hook(name)) for name in hs]
        outputs=torch.empty_like(inputs)
        try:
            for j,x in enumerate(inputs):outputs[j].copy_(block(x[None,:].to('cuda'),**saved)[0][0].cpu())
        finally:
            for handle in handles:handle.remove()
        moments={name:(h/counts[name]).cpu() for name,h in hs.items()}
        p=out/f'layer{i}.pt';torch.save({'h':moments,'counts':counts},p)
        pairs={};group_seconds={}
        for name in ['fc2','self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']:
            module=block.get_submodule(name);h=moments[name].to('cuda')
            score=module.weight.float().abs()*h.diag().clamp_min(0).sqrt()
            start=time.perf_counter();pairs[name],_=ria_groups(score,2,name=f'{i}.{name}',fast=False,lsa=True)
            group_seconds[name]=time.perf_counter()-start
        meta['layers'].append({'block':i,'moment_path':str(p.relative_to(ROOT)),'moment_sha256':digest(p),'pairs':pairs,'group_seconds':group_seconds})
        meta_path.write_text(json.dumps(meta,indent=2));inputs=outputs
        print('Prepared OPT350 block',i,flush=True)
        del hs,moments,h,score
    meta.update(status='completed',seconds=time.perf_counter()-started,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,
                hidden_state_capture_sha256=digest_tensor(tokens))
    meta_path.write_text(json.dumps(meta,indent=2));print('OPT350 calibration complete',seed,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int,default=0);a=p.parse_args()
    torch.set_num_threads(4);torch.manual_seed(a.seed);torch.backends.cuda.matmul.allow_tf32=False;prepare(a.seed)
