"""OPT-1.3B layerwise calibration, matched sensitivity allocation and full PPL."""
import argparse,gc,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np,pandas as pd
from transformers import OPTForCausalLM,AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.run_phase3 import mean_kl
from validation.run_phase4_curves import slice_ffn
from ccpack.moderate import partial_pairs,allocate_units
from ccpack.pair_lsa import ria_pair_groups
from ccpack.dual_ls import row_ls_dual
from ccpack.producer_compaction import compact_ffn
DEST=CACHE/'directions_opt13_batched';LAUNCH=ROOT/'validation/direction_b_launch_v3.json'
LEDGER=ROOT/'validation/results/direction_b.jsonl'

class Captured(Exception):pass

@torch.no_grad()
def compact_if_needed(block,groups,keep):
    """An all-inputs-used support is already compact: preserve module identity."""
    if not bool(keep.any(dim=0).all()):return compact_ffn(block,groups,keep)
    n=block.fc2.in_features
    assert sorted(c for group in groups for c in group)==list(range(n))
    assert all(len(group) in [1,2] for group in groups)
    pairs=torch.tensor([g for g in groups if len(g)==2],device=keep.device,dtype=torch.long).reshape(-1,2)
    singles=torch.tensor([g[0] for g in groups if len(g)==1],device=keep.device,dtype=torch.long)
    if len(pairs):assert torch.all(keep[:,pairs].sum(-1)==1)
    if len(singles):assert torch.all(keep[:,singles])
    assert torch.all(block.fc2.weight[~keep]==0)
    return {'identity_noop':True,'original_width':n,'width':n,'removed_producers':0,
            'removed_fc1_tiles':0,'group_count':len(groups),'groups':groups,
            'guarantee':'No module, parameter, group or selector is changed; all original inputs are selected somewhere.'}

@torch.no_grad()
def prepare(model,tokens,assets):
    out=DEST/'seed0';out.mkdir(parents=True,exist_ok=True);path=out/'manifest.json'
    if path.exists():
        old=json.loads(path.read_text())
        if old.get('complete'):
            assert old['calibration_sha256']==digest_tensor(tokens)
            for layer in old['layers']:assert digest(ROOT/layer['moment_path'])==layer['moment_sha256']
            return old
    hidden=model.config.hidden_size;length=tokens.shape[1]
    inputs=torch.empty((len(tokens),length,hidden),dtype=torch.float16);saved={};counter=0
    def capture(module,args,kwargs):
        nonlocal counter
        inputs[counter].copy_(args[0][0].cpu());counter+=1
        if not saved:saved.update(kwargs)
        raise Captured()
    hook=model.model.decoder.layers[0].register_forward_pre_hook(capture,with_kwargs=True)
    try:
        for ids in tokens:
            try:model.model(ids[None,:].to('cuda'),use_cache=False)
            except Captured:pass
    finally:hook.remove()
    assert counter==len(tokens)
    meta={'calibration_sha256':digest_tensor(tokens),'model_revision':assets['model_revision'],'layers':[]}
    for i,b in enumerate(model.model.decoder.layers):
        h=torch.zeros((b.fc2.in_features,)*2,device='cuda');count=0
        def collect(module,args,result):
            nonlocal count
            x=args[0].reshape(-1,args[0].shape[-1]).float();h.addmm_(x.T,x);count+=len(x)
        hook=b.fc2.register_forward_hook(collect);outputs=torch.empty_like(inputs)
        try:
            for j,x in enumerate(inputs):outputs[j].copy_(b(x[None,:].to('cuda'),**saved)[0][0].cpu())
        finally:hook.remove()
        h/=count;score=b.fc2.weight.float().abs()*h.diag().clamp_min(0).sqrt()
        pairs,pair_diagnostics=ria_pair_groups(score,batch=4,return_diagnostics=True)
        moment=out/f'fc2_{i}.pt';torch.save(h.cpu(),moment)
        meta['layers'].append({'block':i,'moment_path':str(moment.relative_to(ROOT)),
                              'moment_sha256':digest(moment),'pairs':pairs,'tokens':count,
                              'pairing_diagnostics':pair_diagnostics})
        path.write_text(json.dumps(meta,indent=2));inputs=outputs
        del h,score;torch.cuda.empty_cache();print('OPT1.3B calibrated',i,flush=True)
    meta['complete']=True;path.write_text(json.dumps(meta,indent=2));return meta

def moment(meta,i):
    entry=meta['layers'][i];p=ROOT/entry['moment_path'];assert digest(p)==entry['moment_sha256']
    return torch.load(p,weights_only=True).to('cuda')

@torch.no_grad()
def sensitivities(model,tokens,meta):
    path=DEST/'seed0/sensitivity.json'
    values=json.loads(path.read_text()) if path.exists() else {'graph':{},'cc':{},'calibration_sha256':digest_tensor(tokens)}
    assert values['calibration_sha256']==digest_tensor(tokens)
    if values.get('complete'):return values
    inputs=tokens[:4];teacher=[model(ids[None,:].to('cuda'),use_cache=False).logits[0,:-1].cpu() for ids in inputs]
    for i,b in enumerate(model.model.decoder.layers):
        key=str(i);h=moment(meta,i)
        if key not in values['graph']:
            a,c=b.fc1,b.fc2
            try:
                slice_ffn(b,h,c.in_features//2);values['graph'][key]=max(0.,mean_kl(model,teacher,inputs))
            finally:b.fc1,b.fc2=a,c
            path.write_text(json.dumps(values,indent=2))
        if key not in values['cc']:
            w=b.fc2.weight.detach().clone();score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            _,keep=partial_pairs(score,meta['layers'][i]['pairs'],w.shape[1]//2)
            updated=row_ls_dual(w,h,keep,batch_rows=2)
            try:b.fc2.weight.copy_(updated);values['cc'][key]=max(0.,mean_kl(model,teacher,inputs))
            finally:b.fc2.weight.copy_(w)
            path.write_text(json.dumps(values,indent=2));del w,score,keep,updated
        del h;torch.cuda.empty_cache();print('OPT1.3B sensitivity',i,flush=True)
    values['complete']=True;path.write_text(json.dumps(values,indent=2));return values

def work(model,counts):
    tiles=0;shapes={}
    for i,b in enumerate(model.model.decoder.layers):
        for name,layer in b.named_modules():
            if not isinstance(layer,torch.nn.Linear):continue
            m,n=layer.weight.shape
            if name=='fc2' and counts is not None:n=min(n,counts[i])
            shapes[f'{i}.{name}']=[m,n];tiles+=math.ceil(m/128)*math.ceil(n/128)
    head=math.ceil(model.lm_head.in_features/128)*math.ceil(model.lm_head.out_features/128)
    return {'tiles':tiles,'head_tiles':head,'linear_total_tiles':tiles+head,'shapes':shapes}

@torch.no_grad()
def main():
    p=argparse.ArgumentParser();p.add_argument('--recipe',choices=['prepare','dense','graph','cc'],required=True);p.add_argument('--rho',type=float,default=1.)
    args=p.parse_args();config=vars(args);launch=json.loads(LAUNCH.read_text());assert config in launch['plans']
    for name,sha in launch['source_sha256'].items():assert digest(ROOT/name)==sha,name
    rows=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in rows):return
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    assets=json.loads((ROOT/'validation/directions_assets.json').read_text());folder=CACHE/'opt-1.3b'
    for name in ['vocab.json','merges.txt']:assert digest(folder/name)==digest(CACHE/'opt-125m'/name)
    tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True,use_fast=False)
    _,tokens,info=prepare_tokens(tokenizer,0,128,2048)
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':launch['source_sha256'],
         'launch_sha256':digest(LAUNCH),'model_revision':assets['model_revision'],'calibration_sha256':info['token_sha256'],'development_only':True}
    try:
        model=OPTForCausalLM.from_pretrained(folder,torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();started=time.perf_counter()
        if args.recipe=='prepare':
            meta=prepare(model,tokens,assets);sens=sensitivities(model,tokens,meta)
            rec.update(status='completed',calibration_manifest_sha256=digest(DEST/'seed0/manifest.json'),sensitivity_sha256=digest(DEST/'seed0/sensitivity.json'))
        else:
            counts=None;rec['dense_work']=work(model,None);rec['layers']=[]
            if args.recipe!='dense':
                meta=json.loads((DEST/'seed0/manifest.json').read_text());sens=json.loads((DEST/'seed0/sensitivity.json').read_text())
                assert meta['complete'] and sens['complete']
                hdim=model.config.hidden_size;ffn=model.config.ffn_dim;layers=len(model.model.decoder.layers)
                quantum=2*math.ceil(hdim/128);dense=rec['dense_work']['tiles'];cap=quantum*math.floor(dense*args.rho/quantum+1e-9)
                per_unit=quantum if args.recipe=='graph' else quantum//2
                units,_=allocate_units([sens[args.recipe][str(i)] for i in range(layers)],ffn//256,(dense-cap)//per_unit)
                counts=[ffn-128*u for u in units];rec['allocated_parent_tiles']=cap;rec['allocation']=counts
                for i,b in enumerate(model.model.decoder.layers):
                    if counts[i]==ffn:continue
                    h=moment(meta,i)
                    if args.recipe=='graph':detail=slice_ffn(b,h,counts[i])
                    else:
                        w=b.fc2.weight.detach();score=w.float().abs()*h.diag().clamp_min(0).sqrt()
                        groups,keep=partial_pairs(score,meta['layers'][i]['pairs'],counts[i])
                        updated,diag=row_ls_dual(w,h,keep,batch_rows=2,return_diagnostics=True)
                        assert diag['kept_kkt_relative_residual']<1e-4
                        b.fc2.weight.copy_(updated);detail={'solver':diag,'mask_sha256':digest_tensor(keep),'compact':compact_if_needed(b,groups,keep)}
                        del w,score,keep,updated
                    rec['layers'].append({'block':i,**detail});del h;torch.cuda.empty_cache();print('OPT1.3B compressed',args.recipe,args.rho,i,flush=True)
            rec['hardware']=work(model,counts if args.recipe=='cc' else None)
            rec['compression_seconds']=time.perf_counter()-started
            wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
            hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
            rec['validation_sha256']=digest_tensor(wt);rec['heldout_sha256']=digest_tensor(c4)
            rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
            rec['status']='completed';print('RESULT',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['seconds']=time.perf_counter()-started
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed B run')

if __name__=='__main__':main()
