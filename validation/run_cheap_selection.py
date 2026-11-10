"""Frozen cheap-selection development screen; prior reports are preserved."""
import argparse,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd,torch
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.cheap_selection import diagonal_obs_mask,parallel_swap_ls,choose_pair_basis,PairBasisLinear
from ccpack.group_sparsegpt import group_sparsegpt
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs,work_record
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest


@torch.no_grad()
def build(model,config,launch):
    meta,moments=load_cache(config['seed']);counts=launch['allocations'][f"{config['seed']}:{config['rho']}"]
    details=[];saved={};extra_adds=basis_bits=0
    for key,count in counts.items():
        i,name=key.split('.',1);block=model.model.decoder.layers[int(i)];layer=block.get_submodule(name)
        if count==layer.in_features:continue
        w=layer.weight.detach().clone();h=moments[key].cuda()
        score=w.float().abs()*h.diag().clamp_min(0).sqrt()
        groups,initial=partial_pairs(score,meta['pairs'][key],count)
        torch.cuda.synchronize();start=time.perf_counter();audit={};rotated=None;wr=w.float();hr=h
        method=config['method']
        if method=='parallel_all':
            updated,keep,audit=parallel_swap_ls(w,h,groups,initial,cap=w.shape[1])
        elif method=='pair_basis':
            wr,hr,keep,rotated,audit=choose_pair_basis(w,h,groups)
            updated=row_ls_dual(wr,hr,keep).to(w.dtype)
            extra_adds+=audit['extra_additions_per_token'];basis_bits+=audit['basis_bits']
        else:
            if method=='diagonal_obs':keep=diagonal_obs_mask(w,h,groups)
            elif method=='group_sparsegpt':keep,_=group_sparsegpt(w,h,groups)
            elif method=='score_ls':keep=initial
            else:raise ValueError(method)
            updated=row_ls_dual(w,h,keep)
        torch.cuda.synchronize();seconds=time.perf_counter()-start
        assert torch.all(keep.sum(1)==count) and torch.all(updated[~keep]==0)
        delta=updated.float()-wr;error=float(((delta@hr)*delta).sum());energy=float(((wr@hr)*wr).sum())
        if rotated is not None:
            replacement=PairBasisLinear(layer,updated,rotated)
            parent=block.get_submodule(name.rsplit('.',1)[0]) if '.' in name else block
            setattr(parent,name.rsplit('.',1)[-1],replacement)
        else:layer.weight.copy_(updated)
        saved[key]={'weights':updated.cpu(),'keep':keep.cpu(),'groups':groups,'rotated':None if rotated is None else rotated.cpu()}
        details.append({'key':key,'seconds':seconds,'nmse':error/energy,'error':error,'energy':energy,'audit':audit,
            'initial_mask_sha256':digest_tensor(initial),'mask_sha256':digest_tensor(keep),
            'groups_sha256':digest_tensor(torch.tensor([j for g in groups for j in g])),
            'weight_sha256':digest_tensor(updated),'retained_per_row':count})
        print('LAYER',key,method,seconds,error/energy,flush=True)
    folder=CACHE/'cheap_selection';folder.mkdir(exist_ok=True)
    endpoint=folder/f"{config['method']}_rho{config['rho']}_seed{config['seed']}.pt"
    if endpoint.exists():raise RuntimeError('Preserve existing endpoint')
    torch.save(saved,endpoint)
    hw=work_record(counts,'cc');hw.update(extra_additions_per_token=extra_adds,extra_basis_bits=basis_bits,
        producer_compaction=False,physical_cost_measured=False)
    return details,hw,endpoint,meta['calibration_sha256']


def main():
    p=argparse.ArgumentParser();p.add_argument('--launch',required=True);p.add_argument('--index',type=int,required=True)
    args=p.parse_args();launch_path=ROOT/args.launch;launch=json.loads(launch_path.read_text());config=launch['plans'][args.index]
    ledger=ROOT/launch['ledger'];ledger.parent.mkdir(exist_ok=True)
    old=[json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in old):return
    for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
    torch.set_num_threads(4);torch.manual_seed(config['seed']);np.random.seed(config['seed'])
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    held=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/held['token_path'],weights_only=True)
    assert digest_tensor(c4)==held['token_sha256']
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'launch_sha256':digest(launch_path),
        'source_sha256':launch['source_sha256'],'development_only':True,'no_gradient_retraining':True,
        'validation_sha256':digest_tensor(wt),'c4_sha256':digest_tensor(c4)}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        rec['layers'],rec['hardware'],endpoint,rec['calibration_sha256']=build(model,config,launch)
        rec['compression_seconds']=time.perf_counter()-start
        rec['algorithm_seconds']=sum(r['seconds'] for r in rec['layers'])
        rec['endpoint_path']=str(endpoint.relative_to(ROOT));rec['endpoint_sha256']=digest(endpoint)
        rec['validation']=evaluate(model,wt,2048)
        rec['development_c4']=evaluate(model,c4.reshape(1,-1),2048)
        rec['peak_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed'
        print('RESULT',config,rec['validation']['ppl'],rec['development_c4']['ppl'],rec['compression_seconds'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Failed attempt retained')


if __name__=='__main__':main()
