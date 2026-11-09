"""Frozen shared-selection screen, fresh full-model PPL for every declared k."""
import argparse,gc,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np,pandas as pd
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.shared_selection import shared_mask,shared_ls
from ccpack.producer_compaction import compact_ffn
from ccpack.frontier import cc_counts,tile_cap
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.run_compaction_followup import hardware
from validation import run_opt350 as opt350
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
LEDGER=ROOT/'validation/results/direction_a.jsonl'
LAUNCH=ROOT/'validation/direction_a_launch.json'

def settings(model_name,seed,rho):
    if model_name=='opt125':
        meta,moments=load_cache(seed)
        sens=json.loads((CACHE/f'phase3/sensitivity_seed{seed}.json').read_text())
        counts=cc_counts(tile_cap(rho),sens['values'])
        return meta,counts,lambda i:{k.split('.',1)[1]:v for k,v in moments.items() if k.startswith(f'{i}.')},lambda i,n:meta['pairs'][f'{i}.{n}']
    meta=json.loads((opt350.DEST/f'seed{seed}/manifest.json').read_text())
    sens=json.loads((opt350.DEST/f'seed{seed}/sensitivity.json').read_text())
    counts=opt350.allocation('cc_sensitive',rho,sens)
    return meta,counts,lambda i:opt350.layer_moments(meta,i),lambda i,n:meta['layers'][i]['pairs'][n]

@torch.no_grad()
def build(model,model_name,seed,rho,k,cluster):
    meta,counts,get_moments,get_pairs=settings(model_name,seed,rho)
    details=[];saved=0;selector_bits=0;before=hardware(model,counts,model_name)
    for i,b in enumerate(model.model.decoder.layers):
        moments=get_moments(i)
        for name in opt350.NAMES:
            layer=b.get_submodule(name);m,n=layer.weight.shape;count=counts[f'{i}.{name}']
            if count==n:continue
            # Declared moderate budgets do not compress attention: do not
            # silently allow permutations across attention head boundaries.
            if name!='fc2':raise ValueError('Screen declared for FC2 only')
            h=moments[name].to('cuda');w=layer.weight.detach()
            score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            groups,keep,order=shared_mask(score,get_pairs(i,name),count,k,cluster)
            updated,diagnostics=shared_ls(w,h,keep,order,k)
            delta=updated.float()-w.float()
            energy=float(((w.float()@h)*w.float()).sum())
            error=float(((delta@h)*delta).sum())
            layer.weight.copy_(updated)
            compact=compact_ffn(b,groups,keep)
            bits=math.ceil(m/k)*sum(len(g)>1 for g in compact['groups'])
            selector_bits+=bits;saved+=compact['removed_fc1_tiles']
            details.append({'key':f'{i}.{name}','k':k,'cluster':cluster,'solver':diagnostics,
                'mask_sha256':digest_tensor(keep),'row_order':order.cpu().tolist(),
                'row_order_sha256':digest_tensor(order),'compact':compact,'selector_bits':bits,
                'calibration_error':error,'calibration_energy':energy,'local_nmse':error/max(energy,1e-20),
                'output_order':'original; clustered hardware would require explicit output placement/scatter'})
        print('Shared selection block',model_name,k,cluster,i,flush=True)
    result=hardware(model,counts,model_name)
    result.update(parent_tiles=before['tiles'],removed_fc1_tiles=saved,selector_bits=selector_bits,
                  row_permutation_bits=sum(len(d['row_order'])*math.ceil(math.log2(len(d['row_order']))) for d in details) if cluster else 0)
    assert result['tiles']==before['tiles']-saved
    return details,result,meta['calibration_sha256']

def main():
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['opt125','opt350'],required=True)
    p.add_argument('--k',type=int,required=True);p.add_argument('--cluster',action='store_true');p.add_argument('--seed',type=int,default=0)
    args=p.parse_args();config=vars(args);rho=.875 if args.model=='opt125' else .9
    launch=json.loads(LAUNCH.read_text());assert config in launch['plans']
    for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
    rows=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(x['config']==config and x['status']=='completed' for x in rows):return
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    folder=CACHE/('opt-125m' if args.model=='opt125' else 'opt-350m')
    tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True,use_fast=False)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
    rec={'config':config,'rho':rho,'started_utc':datetime.now(timezone.utc).isoformat(),
        'source_sha256':launch['source_sha256'],'launch_sha256':digest(LAUNCH),'development_only':True,
        'validation_sha256':digest_tensor(wt),'heldout_sha256':digest_tensor(c4)}
    try:
        model=OPTForCausalLM.from_pretrained(folder,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        rec['layers'],rec['hardware'],rec['calibration_sha256']=build(model,args.model,args.seed,rho,args.k,args.cluster)
        rec['compression_seconds']=time.perf_counter()-start
        rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed'
        print('RESULT',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],rec['hardware']['tiles'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed A run')

if __name__=='__main__':main()
