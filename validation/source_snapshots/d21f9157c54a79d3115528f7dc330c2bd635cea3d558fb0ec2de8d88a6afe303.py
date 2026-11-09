"""Second-model development check at matched 128-square block tile budgets."""
import argparse,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.prepare_opt350 import DEST
from validation.run_phase3 import mean_kl
from validation.run_phase4_curves import slice_ffn
from ccpack.moderate import partial_pairs,allocate_units
from ccpack.frontier import balanced_units
from ccpack.dual_ls import row_ls_dual
from ccpack.core import pack
from validation.provenance import snapshot
LEDGER=ROOT/'validation/results/opt350_phase4.jsonl'
NAMES=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']

def tile_cap(rho):return 16*math.floor(18432*rho/16+1e-9)
def layer_moments(meta,i):
    p=ROOT/meta['layers'][i]['moment_path'];assert digest(p)==meta['layers'][i]['moment_sha256']
    return torch.load(p,weights_only=True)['h']

def allocation(method,rho,values):
    cap=tile_cap(rho);saved=18432-cap
    if method=='graph_sensitive':
        units=allocate_units([values['graph'][str(i)] for i in range(24)],16,saved//16)[0]
        return {str(i):4096-128*u for i,u in enumerate(units)}
    counts={f'{i}.{name}':4096 if name=='fc2' else 1024 for i in range(24) for name in NAMES}
    first=min(saved//8,384);rest=saved//8-first
    keys=[f'{i}.fc2' for i in range(24)]
    units=balanced_units(24,16,first) if method=='cc_fixed' else allocate_units([values['cc'][k] for k in keys],16,first)[0]
    for k,u in zip(keys,units):counts[k]-=128*u
    keys=[f'{i}.{name}' for i in range(24) for name in ['self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']]
    units=balanced_units(72,4,rest) if method=='cc_fixed' else allocate_units([values['cc'][k] for k in keys],4,rest)[0]
    for k,u in zip(keys,units):counts[k]-=128*u
    return counts

@torch.no_grad()
def sensitivity(model,calibration,meta,out):
    path=out/'sensitivity.json'
    if path.exists():
        obj=json.loads(path.read_text());assert obj['calibration_sha256']==meta['calibration_sha256']
    else:obj={'cc':{},'graph':{},'calibration_sha256':meta['calibration_sha256'],'source_sha256':digest(Path(__file__))}
    inputs=calibration[:4];teacher=[model(x[None,:].to('cuda'),use_cache=False).logits[0,:-1].cpu() for x in inputs]
    for i,b in enumerate(model.model.decoder.layers):
        moments=layer_moments(meta,i)
        if str(i) not in obj['graph']:
            a,c=b.fc1,b.fc2
            try:
                slice_ffn(b,moments['fc2'].to('cuda'),2048);obj['graph'][str(i)]=max(0.,mean_kl(model,teacher,inputs))
            finally:b.fc1,b.fc2=a,c
            path.write_text(json.dumps(obj,indent=2))
        for name in ['fc2','self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']:
            key=f'{i}.{name}'
            if key in obj['cc']:continue
            module=b.get_submodule(name);w=module.weight.detach().clone();h=moments[name].to('cuda')
            score=w.float().abs()*h.diag().clamp_min(0).sqrt();_,keep=partial_pairs(score,meta['layers'][i]['pairs'][name],w.shape[1]//2)
            updated=row_ls_dual(w,h,keep)
            try:module.weight.copy_(updated);obj['cc'][key]=max(0.,mean_kl(model,teacher,inputs))
            finally:module.weight.copy_(w)
            path.write_text(json.dumps(obj,indent=2))
        print('OPT350 sensitivity',i,flush=True)
    obj['status']='completed';path.write_text(json.dumps(obj,indent=2));return obj

@torch.no_grad()
def compress(model,method,counts,meta):
    details=[];verified=False
    for i,b in enumerate(model.model.decoder.layers):
        moments=layer_moments(meta,i)
        if method=='graph_sensitive':
            details.append({'block':i,**slice_ffn(b,moments['fc2'].to('cuda'),counts[str(i)])});continue
        for name in NAMES:
            module=b.get_submodule(name);w=module.weight.detach();key=f'{i}.{name}';count=counts[key]
            if count==w.shape[1]:continue
            h=moments[name].to('cuda');score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            groups,keep=partial_pairs(score,meta['layers'][i]['pairs'][name],count)
            updated,diagnostics=row_ls_dual(w,h,keep,return_diagnostics=True)
            assert diagnostics['kept_kkt_relative_residual']<1e-4
            if not verified:
                packed,_=pack(updated.float().cpu().numpy(),groups,allowed=keep.cpu().numpy())
                x=np.random.default_rng(350).normal(size=(w.shape[1],3)).astype('float32')
                np.testing.assert_allclose(packed.matmul(x),updated.float().cpu().numpy()@x,rtol=4e-4,atol=8e-5);verified=True
            module.weight.copy_(updated)
            details.append({'key':key,'groups':count,'mask_sha256':digest_tensor(keep),'weight_sha256':digest_tensor(updated),'solver':diagnostics})
        print('Compressed OPT350 block',i,flush=True)
    return details

def main():
    p=argparse.ArgumentParser();p.add_argument('--recipe',choices=['dense','sensitivity','cc_fixed','cc_sensitive','graph_sensitive'],required=True);p.add_argument('--rho',type=float,default=1.);p.add_argument('--seed',type=int,default=0);args=p.parse_args()
    config=vars(args)
    if LEDGER.exists() and any(r.get('config')==config and r.get('status')=='completed' for r in map(json.loads,LEDGER.read_text().splitlines())):return
    assert json.loads((ROOT/'validation/results/dual_ls_gpu.json').read_text())['passed']
    torch.set_num_threads(4);torch.manual_seed(args.seed);torch.backends.cuda.matmul.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-350m',use_fast=False,local_files_only=True)
    _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'status':'started',
         'model':'facebook/opt-350m','model_revision':json.loads((ROOT/'validation/phase4_assets.json').read_text())['opt350m_revision'],
         'calibration_sha256':info['token_sha256'],'validation_sha256':digest_tensor(wt),'heldout_sha256':digest_tensor(c4),
         'source_sha256':snapshot([Path(__file__),ROOT/'ccpack/dual_ls.py',ROOT/'validation/prepare_opt350.py',ROOT/'validation/run_phase4_curves.py',ROOT/'validation/PHASE4_SECOND_MODEL_PROTOCOL.md']),
         'development_only':True,'precision':'FP16 weights/inference; FP32 moments/anchored LS; TF32 disabled'}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        if args.recipe!='dense':
            out=DEST/f'seed{args.seed}';meta=json.loads((out/'manifest.json').read_text());assert meta['status']=='completed' and meta['calibration_sha256']==info['token_sha256']
            if args.recipe=='sensitivity':sensitivity(model,calibration,meta,out);return
            values=json.loads((out/'sensitivity.json').read_text()) if args.recipe!='cc_fixed' else None
            if values:assert values['status']=='completed'
            counts=allocation(args.recipe,args.rho,values);rec['allocation']=counts;rec['layers']=compress(model,args.recipe,counts,meta)
        rec['compression_seconds']=time.perf_counter()-start
        shapes={name:list(param.shape) for name,param in model.named_parameters() if '.layers.' in name and param.ndim==2}
        if args.recipe.startswith('cc_'):
            tiles=sum(math.ceil(m/128)*math.ceil(counts[k.split('.layers.',1)[1].removesuffix('.weight')]/128) for k,(m,n) in shapes.items())
        else:tiles=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values())
        assert tiles==(18432 if args.recipe=='dense' else tile_cap(args.rho))
        rec['hardware']={'tiles':tiles,'dense_tiles':18432,'head_tiles':1572,'input_output_projection_tiles':64,
                         'ideal_decode_linear_ratio':20068/(tiles+1636),'block_shapes':shapes,'claim':'Tile work only; routing and other operators excluded.'}
        rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed'
        print('RESULT',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        if args.recipe!='sensitivity' or rec['status']=='failed':
            rec['finished_utc']=datetime.now(timezone.utc).isoformat()
            with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed OPT350 attempt')

if __name__=='__main__':main()
