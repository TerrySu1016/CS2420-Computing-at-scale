"""Scoped OPT interventions and nonuniform packing; separate append-only ledger."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from validation.run_opt import CACHE, digest_tensor, evaluate, prepare_tokens
from validation.run_g2 import initial_inputs
from ccpack import make_groups, optimize_groups, pack
from ccpack.torch_methods import fixed_mask_obs, ria_groups, row_ls, channel_ls

FAMILIES = ['self_attn.k_proj', 'self_attn.v_proj', 'self_attn.q_proj', 'self_attn.out_proj', 'fc1', 'fc2']


def budgets(spec, layers=12):
    """Keys can be a family or block.family; unspecified operators remain dense."""
    result = {}
    legal = set(FAMILIES) | {f'{i}.{n}' for i in range(layers) for n in FAMILIES}
    if not set(spec) <= legal:
        raise ValueError(f'Unknown budget keys: {set(spec)-legal}')
    for i in range(layers):
        for name in FAMILIES:
            rho = float(spec.get(f'{i}.{name}', spec.get(name, 1.)))
            if not .5 <= rho <= 1.:
                raise ValueError('This experiment supports singleton/pair packing only')
            result[(i, name)] = rho
    return result


def tile_record(layers, width=128, height=128):
    dense = sum(math.ceil(r['shape'][0]/height)*math.ceil(r['shape'][1]/width) for r in layers)
    packed = sum(math.ceil(r['shape'][0]/height)*math.ceil(r['groups']/width) for r in layers)
    return {'array_rows':height,'array_columns':width,'dense_tiles':dense,'packed_tiles':packed,
            'ideal_tile_speedup':dense/packed,
            'packed_slot_ratio':sum(r['shape'][0]*r['groups'] for r in layers)/sum(math.prod(r['shape']) for r in layers),
            'claim':'Equal per-tile work only; includes uncompressed block matrices; excludes routing and other operators.'}


@torch.no_grad()
def compress_scoped(model, calibration, allocation, grouping, compensation, seed):
    inputs, attention_mask = initial_inputs(model, calibration)
    outputs = torch.empty_like(inputs)
    records = []
    for bi, block in enumerate(model.model.decoder.layers):
        matrices = {n:m for n,m in block.named_modules() if isinstance(m, torch.nn.Linear)}
        selected = {n:m for n,m in matrices.items() if allocation[(bi,n)] < 1}
        covariance = {n:torch.zeros((m.in_features,m.in_features),device='cuda') for n,m in selected.items()}
        counts = {n:0 for n in selected}
        def hook(name):
            def collect(module, args, output):
                x=args[0].reshape(-1,args[0].shape[-1]).float()
                covariance[name].addmm_(x.T,x)
                counts[name]+=len(x)
            return collect
        if selected:
            handles=[m.register_forward_hook(hook(n)) for n,m in selected.items()]
            try:
                for j in range(len(inputs)):
                    block(inputs[j:j+1],attention_mask=attention_mask)
            finally:
                for handle in handles:handle.remove()
        for name,module in matrices.items():
            m,n=module.weight.shape
            count=math.ceil(allocation[(bi,name)]*n)
            rec={'block':bi,'matrix':name,'shape':[m,n],'groups':count,'retained_count':m*count,'compressed':count<n}
            if count==n:
                records.append(rec)
                continue
            start=time.perf_counter()
            w=module.weight.detach().clone()
            h=covariance.pop(name)/counts[name]
            score=w.float().abs()*h.diag().clamp_min(0).sqrt()[None,:]
            metadata={}
            if grouping=='channel':
                indices=torch.argsort(w.float().norm(dim=0)*h.diag().clamp_min(0).sqrt(),descending=True,stable=True)[:count]
                keep=torch.zeros_like(w,dtype=torch.bool);keep[:,indices]=True
                groups=[[int(k)] for k in indices.cpu()]
            elif grouping=='ria_wanda':
                if count*2!=n:raise ValueError('Official RIA adapter requires full pairs in this experiment')
                groups,keep=ria_groups(score,2,name=name,fast=False,lsa=True)
            else:
                groups=make_groups(n,count,2)
                if grouping=='swap':
                    groups,metadata=optimize_groups(score.cpu().numpy()**2,groups,proposals=4*n,seed=seed+bi)
                elif grouping=='pair_cov':
                    from ccpack.pair_cov import optimize_pair_groups
                    groups,metadata=optimize_pair_groups(score.cpu().numpy()**2,h.cpu().numpy(),groups,proposals=4*n,seed=seed+bi)
                _,mask=pack(w.float().cpu().numpy(),groups,score.cpu().numpy(),allowed=np.ones((m,n),dtype=bool))
                keep=torch.from_numpy(mask).to(w.device)
            assert len(groups)==count and torch.all(keep.sum(1)==count)
            if compensation=='exact_ls':
                updated=channel_ls(w,h,indices) if grouping=='channel' else row_ls(w,h,keep)
            elif compensation=='obs':updated=fixed_mask_obs(w,h,keep)
            elif compensation=='none':updated=w*keep
            else:raise ValueError(compensation)
            assert torch.isfinite(updated).all() and torch.all(updated[~keep]==0)
            if hasattr(model, '_phase2_masks'):
                model._phase2_masks[f'{bi}.{name}']=keep.cpu()
            delta=updated.float()-w.float()
            nmse=(torch.sum((delta@h)*delta)/torch.sum((w.float()@h)*w.float()).clamp_min(1e-20)).item()
            module.weight.copy_(updated)
            # Independently verify actual packed execution for the first compressed matrix.
            if not any(r.get('packed_verified') for r in records):
                if grouping!='channel':
                    packed,_=pack(updated.float().cpu().numpy(),groups,allowed=keep.cpu().numpy())
                    x=np.random.default_rng(9).normal(size=(n,3)).astype('float32')
                    np.testing.assert_allclose(packed.matmul(x),updated.float().cpu().numpy()@x,atol=2e-5,rtol=2e-4)
                    rec['packed_verified']=True
            torch.cuda.synchronize()
            rec.update(calibration_local_nmse=nmse,method_seconds=time.perf_counter()-start,max_group_size=max(map(len,groups)),**metadata)
            records.append(rec)
            print('Compressed',bi,name,'groups',count,'NMSE',round(nmse,7),flush=True)
            del h,w,score,keep,updated,delta
        for j in range(len(inputs)):
            outputs[j]=block(inputs[j:j+1],attention_mask=attention_mask)[0][0]
        inputs,outputs=outputs,inputs
    return records


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--name',required=True)
    parser.add_argument('--budget-json',required=True,help='JSON mapping family or block.family to retained fraction')
    parser.add_argument('--grouping',choices=['fixed','swap','ria_wanda','pair_cov','channel'],default='fixed')
    parser.add_argument('--compensation',choices=['exact_ls','obs','none'],default='exact_ls')
    parser.add_argument('--seed',type=int,default=0)
    parser.add_argument('--eval-split',choices=['validation','test'],default='validation')
    parser.add_argument('--output',default='validation/results/phase2_opt125m.jsonl')
    parser.add_argument('--save-weights',default='')
    args=parser.parse_args()
    allocation=budgets(json.loads(args.budget_json))
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    output=ROOT/args.output;output.parent.mkdir(parents=True,exist_ok=True)
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    test,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    if args.eval_split=='validation':
        texts=pd.read_parquet(CACHE/'wikitext2'/'validation.parquet')['text'].tolist()
        tokens=tokenizer('\n\n'.join(texts),return_tensors='pt').input_ids
    else:tokens=test
    paths=[Path(__file__),ROOT/'ccpack/core.py',ROOT/'ccpack/torch_methods.py',ROOT/'validation/run_g2.py',ROOT/'validation/run_opt.py',ROOT/'validation/phase2_protocol.json']
    if args.grouping=='pair_cov':paths.append(ROOT/'ccpack/pair_cov.py')
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'config':vars(args),'status':'started',
            'phase':'adaptive second-stage research','eval_split':'WikiText-2 '+args.eval_split,
            'calibration_sha256':info['token_sha256'],'evaluation_sha256':digest_tensor(tokens),
            'allocation':{f'{i}.{n}':v for (i,n),v in allocation.items()},
            'code_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
            'device':torch.cuda.get_device_name(0)}
    snapshots=ROOT/'validation/source_snapshots';snapshots.mkdir(exist_ok=True)
    for source in paths:
        snapshot=snapshots/(record['code_sha256'][str(source.relative_to(ROOT))]+source.suffix)
        if not snapshot.exists():snapshot.write_bytes(source.read_bytes())
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False
        if args.save_weights:model._phase2_masks={}
        torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
        record['layers']=compress_scoped(model,calibration,allocation,args.grouping,args.compensation,args.seed)
        torch.cuda.synchronize();record['compression_seconds']=time.perf_counter()-start
        record['hardware']=tile_record(record['layers'])
        record.update(evaluate(model,tokens,2048))
        record['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        if args.save_weights:
            target=ROOT/args.save_weights
            if target.exists():raise FileExistsError(target)
            target.parent.mkdir(parents=True,exist_ok=True)
            weights={f'{i}.{name}':mod.weight.detach().cpu() for i,b in enumerate(model.model.decoder.layers)
                     for name,mod in b.named_modules() if isinstance(mod,torch.nn.Linear) and f'{i}.{name}' in model._phase2_masks}
            torch.save({'weights':weights,'masks':model._phase2_masks},target)
            record['weight_file']=str(target.relative_to(ROOT))
            record['weight_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
        record['status']='completed'
        print('RESULT',json.dumps({k:v for k,v in record.items() if k not in ['layers','window_nll','allocation','code_sha256']}),flush=True)
    except Exception as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        with output.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
    if record['status']!='completed':raise RuntimeError('Failed run retained in phase 2 ledger')


if __name__=='__main__':main()
