"""Imported branch fits, original-dense and explicit packed FP16 evaluation."""
import argparse,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import torch,pandas as pd
from transformers import AutoTokenizer
from validation.lc_20261201 import run as base
from validation.lc_branch_20261201.adapter import fit
from ccpack.linear_combination import LCLinear
from ccpack.moderate import partial_pairs
from validation.run_opt import evaluate,digest_tensor


def name(a):return f'opt{a.model}_branch_r{a.rho:g}_s{a.seed}_{a.c_method}{a.points}'


@torch.no_grad()
def job(a):
    out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=True)
    key=name(a);rp=out/(key+'.json')
    if rp.exists() and json.loads(rp.read_text())['status']=='completed':return
    torch.set_num_threads(4);torch.manual_seed(a.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    source_names=['ccpack/lc.py','validation/lc_branch_20261201/adapter.py',
                  'validation/lc_branch_20261201/run.py','validation/lc_branch_20261201/PROTOCOL.md',
                  'validation/lc_20261201/run.py','ccpack/linear_combination.py',
                  'ccpack/moderate.py','ccpack/frontier.py','validation/run_opt.py',
                  'validation/lc_branch_20261201/delegation.py']
    record=dict(status='running',config={k:getattr(a,k) for k in ('model','seed','rho','c_method','points')},
                upstream_commit='ab9e53acb92c9a2ee0cc478dafa9692283e51853',
                started_utc=datetime.now(timezone.utc).isoformat(),no_gradient_retraining=True,
                development_only=True,gpu=torch.cuda.get_device_name(),torch=torch.__version__,
                source_sha256={n:base.sha(ROOT/n) for n in source_names})
    source_dir=out/'sources';source_dir.mkdir(exist_ok=True)
    for n,d in record['source_sha256'].items():(source_dir/(d+Path(n).suffix)).write_bytes((ROOT/n).read_bytes())
    base.save(rp,record);start=time.perf_counter()
    try:
        model,location=base.load_model(a.model)
        tokenizer=AutoTokenizer.from_pretrained(location,use_fast=False,local_files_only=True)
        tokens=torch.load(base.CACHE/f'tokens/c4_seed{a.seed}_n128_t2048.pt',weights_only=True)
        c4=torch.load(base.CACHE/'tokens/c4_seed38_n64_t2048.pt',weights_only=True)
        wt=tokenizer('\n\n'.join(pd.read_parquet(base.CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        record.update(calibration_sha256=digest_tensor(tokens),heldout_sha256=digest_tensor(c4),validation_sha256=digest_tensor(wt))
        work=Path(a.preparation_root) if a.preparation_root else out/'cache'
        pairs,values,load,prov=base.prepare(model,tokens,a.model,a.seed,work,use_existing=(a.model=='125m'))
        record['preparation']=prov
        counts,cap,dense=base.allocate(model,a.rho,values);record['allocation']=counts
        assert cap==sum(math.ceil(b.get_submodule(n).weight.shape[0]/128)*math.ceil(counts[f'{i}.{n}']/128)
                        for i,b in enumerate(model.model.decoder.layers) for n in base.FAMILIES)
        record['hardware']=dict(tiles=cap,dense_tiles=dense,representation='variable-scale four-stream LC',
                                scope='decoder linear tiles; not full-model latency')
        endpoints={};details=[];started=time.perf_counter();torch.cuda.reset_peak_memory_stats()
        for i,b in enumerate(model.model.decoder.layers):
            moments=load(i)
            for n in base.ACTIVE:
                k=f'{i}.{n}';module=b.get_submodule(n);w=module.weight.detach()
                if counts[k]==w.shape[1]:continue
                h=moments[n].to('cuda');score=w.float().abs()*h.diag().clamp_min(0).sqrt()
                groups,keep=partial_pairs(score,pairs[k],counts[k])
                updated,e,info=fit(w,h,groups,a.c_method,a.points,a.batch_rows)
                info.update(key=k,mask_sha256=digest_tensor(keep),effective_weight_sha256=digest_tensor(updated))
                module.weight.copy_(updated)
                endpoints[k]={n:v.cpu() if torch.is_tensor(v) else v for n,v in e.items()}
                if module.bias is not None:endpoints[k]['bias']=module.bias.detach().cpu()
                details.append(info);print('FIT',k,info['mixed_cells'],round(info['fit_seconds'],2),flush=True)
            record['layers']=details;base.save(rp,record)
        torch.cuda.synchronize();record['compression_seconds']=time.perf_counter()-started
        record['search_seconds']=sum(x['search_seconds'] for x in details)
        ep=out/'endpoints'/(key+'.pt');ep.parent.mkdir(exist_ok=True);torch.save(endpoints,ep)
        record.update(endpoint_file=str(ep.relative_to(out)),endpoint_sha256=base.sha(ep))
        record['original_dense_validation']=evaluate(model,wt,2048)
        record['original_dense_c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        base.save(rp,record)
        for k,e in endpoints.items():
            i,n=k.split('.',1);b=model.model.decoder.layers[int(i)]
            parent,_,leaf=n.rpartition('.');owner=b.get_submodule(parent) if parent else b
            e={n:v.to('cuda') if torch.is_tensor(v) else v for n,v in e.items()}
            setattr(owner,leaf,LCLinear(e,e.get('bias')).eval())
        record['validation']=evaluate(model,wt,2048)
        record['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        record.update(status='completed',peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        print('RESULT',key,record['validation']['ppl'],record['c4_heldout']['ppl'],flush=True)
    except Exception as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        record.update(finished_utc=datetime.now(timezone.utc).isoformat(),total_seconds=time.perf_counter()-start)
        base.save(rp,record)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',choices=['125m','350m','1.3b'],required=True)
    p.add_argument('--seed',type=int,default=0);p.add_argument('--rho',type=float,default=.75)
    p.add_argument('--c-method',choices=['grid','refine','alternate'],default='grid');p.add_argument('--points',type=int,default=41)
    p.add_argument('--batch-rows',type=int,default=4);p.add_argument('--preparation-root');p.add_argument('--output',required=True)
    from validation.lc_branch_20261201.delegation import maybe_import
    args=p.parse_args()
    if not maybe_import(args):job(args)
