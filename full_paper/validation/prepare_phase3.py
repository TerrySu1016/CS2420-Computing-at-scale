"""Frozen evaluation documents and reusable dense calibration/RIA components."""
import argparse
from datetime import datetime,timezone
import hashlib,json
from pathlib import Path
import sys,time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from validation.run_opt import CACHE,prepare_tokens,digest_tensor
from ccpack.torch_methods import ria_groups

DIRECTORY=CACHE/'phase3'


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def prepare_heldout(tokenizer):
    path=ROOT/'validation/phase3_holdout.json'
    if path.exists():return json.loads(path.read_text())
    excluded=[]
    for seed in range(3):
        _,_,info=prepare_tokens(tokenizer,seed,128,2048);excluded+=info['samples']
    old=json.loads((CACHE/'tokens/c4_seed17_n16_t2048.json').read_text());excluded+=old['samples']
    for seed in range(29,100):
        _,tokens,info=prepare_tokens(tokenizer,seed,64,2048)
        if len({x['document_index'] for x in info['samples']})!=64:continue
        if any({x[k] for x in info['samples']}&{x[k] for x in excluded} for k in ['document_index','text_sha256']):continue
        result={'declared_before_model_evaluation':True,'sample_seed':seed,'samples':64,'seqlen':2048,
                'token_path':str((CACHE/'tokens'/f'c4_seed{seed}_n64_t2048.pt').relative_to(ROOT)),
                'token_sha256':info['token_sha256'],'document_and_content_disjoint':True,
                'excluded':'C4 calibration seeds 0/1/2 (128 each) and old mechanism seed17 (16)',
                'sample_manifest':str((CACHE/'tokens'/f'c4_seed{seed}_n64_t2048.json').relative_to(ROOT)),
                'note':'A new document-disjoint sample within the pinned C4 training shard, not the official C4 validation benchmark.'}
        path.write_text(json.dumps(result,indent=2),encoding='utf-8');return result
    raise RuntimeError('No disjoint evaluation set in the declared candidate range')


@torch.no_grad()
def calibrate(model,tokens):
    selected={f'{i}.{name}':m for i,b in enumerate(model.model.decoder.layers) for name,m in b.named_modules() if isinstance(m,torch.nn.Linear)}
    h={key:torch.zeros((m.in_features,m.in_features),device='cuda') for key,m in selected.items()}
    count={key:0 for key in selected}
    def hook(key):
        def collect(module,args,output):
            x=args[0].reshape(-1,args[0].shape[-1]).float();h[key].addmm_(x.T,x);count[key]+=len(x)
        return collect
    handles=[m.register_forward_hook(hook(k)) for k,m in selected.items()]
    try:
        for j,ids in enumerate(tokens):
            model.model(ids[None,:].to('cuda'),use_cache=False)
            if (j+1)%16==0:print('Dense calibration',j+1,flush=True)
    finally:
        for handle in handles:handle.remove()
    return {k:(v/count[k]).cpu() for k,v in h.items()},count


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,required=True);args=parser.parse_args()
    DIRECTORY.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    prepare_heldout(tokenizer)
    _,tokens,info=prepare_tokens(tokenizer,args.seed,128,2048)
    meta_path=DIRECTORY/f'cache_seed{args.seed}.json';h_path=DIRECTORY/f'moments_seed{args.seed}.pt'
    meta=json.loads(meta_path.read_text()) if meta_path.exists() else {'seed':args.seed,'pairs':{},'pair_seconds':{},'calibration_sha256':info['token_sha256']}
    assert meta['calibration_sha256']==info['token_sha256']
    if meta.get('status')=='completed':
        assert digest(h_path)==meta['moment_sha256'];print('Cache already complete',args.seed);return
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
    model.config.use_cache=False;torch.cuda.reset_peak_memory_stats()
    if h_path.exists():
        assert digest(h_path)==meta['moment_sha256'];state=torch.load(h_path,map_location='cpu',weights_only=True)
    else:
        start=time.perf_counter();h,counts=calibrate(model,tokens)
        state={'h':h,'counts':counts};torch.save(state,h_path)
        meta.update(calibration_seconds=time.perf_counter()-start,moment_sha256=digest(h_path),moment_path=str(h_path.relative_to(ROOT)))
        meta_path.write_text(json.dumps(meta,indent=2),encoding='utf-8')
    for i,block in enumerate(model.model.decoder.layers):
        for name,module in block.named_modules():
            if not isinstance(module,torch.nn.Linear):continue
            key=f'{i}.{name}'
            if key in meta['pairs']:continue
            h=state['h'][key].to('cuda');score=module.weight.detach().float().abs()*h.diag().clamp_min(0).sqrt()[None,:]
            start=time.perf_counter();pairs,keep=ria_groups(score,2,name=key,fast=False,lsa=True)
            assert torch.all(keep.sum(1)==module.in_features//2)
            meta['pairs'][key]=pairs;meta['pair_seconds'][key]=time.perf_counter()-start
            meta_path.write_text(json.dumps(meta,indent=2),encoding='utf-8')
            print('Prepared RIA partition',key,flush=True)
            del h,score,keep
    meta.update(status='completed',finished_utc=datetime.now(timezone.utc).isoformat(),
                peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,
                source_sha256={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__),ROOT/'ccpack/torch_methods.py',ROOT/'validation/phase3_protocol.json']})
    meta_path.write_text(json.dumps(meta,indent=2),encoding='utf-8');print('DONE cache seed',args.seed,flush=True)


if __name__=='__main__':main()
