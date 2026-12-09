"""Frozen moderate-budget recipes on validation and new disjoint C4 documents."""
import argparse
from datetime import datetime,timezone
import hashlib,json,math
from pathlib import Path
import sys,time,traceback
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.prepare_phase3 import DIRECTORY,digest
from ccpack.moderate import partial_pairs,InputSelectedLinear,allocation,work_record
from ccpack.torch_methods import row_ls,channel_ls
from ccpack.core import pack


def module(model,key):
    i,name=key.split('.',1)
    return model.model.decoder.layers[int(i)].get_submodule(name)


def load_cache(seed):
    path=DIRECTORY/f'cache_seed{seed}.json';meta=json.loads(path.read_text())
    assert meta['status']=='completed'
    h_path=ROOT/meta['moment_path'];assert digest(h_path)==meta['moment_sha256']
    return meta,torch.load(h_path,map_location='cpu',weights_only=True)['h']


def score_and_mask(model,key,h,pairs,count):
    w=module(model,key).weight.detach()
    score=w.float().abs()*h.diag().clamp_min(0).sqrt()[None,:]
    return partial_pairs(score,pairs,count)


@torch.no_grad()
def mean_kl(model,teacher,inputs):
    total=0.;count=0
    for ids,reference in zip(inputs,teacher):
        logits=model(ids[None,:].to('cuda'),use_cache=False).logits[0,:-1]
        for start in range(0,len(logits),128):
            target=reference[start:start+128].to('cuda').float()
            observed=logits[start:start+128].float()
            logp=target.log_softmax(-1);logq=observed.log_softmax(-1)
            total+=(logp.exp()*(logp-logq)).sum().item();count+=len(target)
        del logits
    return total/count


@torch.no_grad()
def sensitivity(seed,model,calibration,meta,moments):
    path=DIRECTORY/f'sensitivity_seed{seed}.json'
    if path.exists():
        result=json.loads(path.read_text())
        assert result['moment_sha256']==meta['moment_sha256'] and result['input_sha256']==digest_tensor(calibration[:4])
        return result
    start=time.perf_counter();inputs=calibration[:4]
    teacher=[model(ids[None,:].to('cuda'),use_cache=False).logits[0,:-1].detach().cpu() for ids in inputs]
    keys=[f'{i}.{name}' for i in range(12) for name in ['fc2','self_attn.q_proj','self_attn.k_proj','self_attn.out_proj']]
    values={};details=[]
    for key in keys:
        layer=module(model,key);w=layer.weight.detach().clone();h=moments[key].to('cuda')
        _,keep=score_and_mask(model,key,h,meta['pairs'][key],w.shape[1]//2)
        updated=row_ls(w,h,keep)
        try:
            layer.weight.copy_(updated);raw=mean_kl(model,teacher,inputs)
        finally:layer.weight.copy_(w)
        values[key]=max(raw,0.)
        delta=updated.float()-w.float()
        nmse=(torch.sum((delta@h)*delta)/torch.sum((w.float()@h)*w.float()).clamp_min(1e-20)).item()
        details.append({'key':key,'raw_kl':raw,'half_column_calibration_nmse':nmse})
        print('Calibration sensitivity',key,values[key],flush=True)
    result={'seed':seed,'values':values,'details':details,'seconds':time.perf_counter()-start,
            'moment_sha256':meta['moment_sha256'],'input_sha256':digest_tensor(inputs),
            'calibration_sequences':4,'prediction_positions':4*2047,
            'definition':'Mean KL(dense || one half-column operator intervention), first four calibration sequences. No task/evaluation outcomes enter allocation.',
            'source_sha256':digest(Path(__file__))}
    path.write_text(json.dumps(result,indent=2),encoding='utf-8');return result


@torch.no_grad()
def compress(model,counts,meta,moments,channel):
    records=[];verified=False
    for key,count in counts.items():
        layer=module(model,key);m,n=layer.weight.shape
        if count==n:
            w=layer.weight.detach().float();h=moments[key].to('cuda')
            energy=torch.sum((w@h)*w).item()
            records.append({'key':key,'shape':[m,n],'groups':n,'retained_values':m*n,
                            'paired_groups':0,'singleton_groups':n,'compressed':False,
                            'calibration_local_nmse':0.,'calibration_error':0.,'calibration_energy':energy,
                            'reference_execution_checked':False})
            continue
        w=layer.weight.detach().clone();h=moments[key].to('cuda')
        checked=False
        if channel:
            importance=w.float().norm(dim=0)*h.diag().clamp_min(0).sqrt()
            indices=torch.argsort(importance,descending=True,stable=True)[:count]
            keep=torch.zeros_like(w,dtype=torch.bool);keep[:,indices]=True
            updated=channel_ls(w,h,indices)
            compact=InputSelectedLinear(layer,updated,indices).eval()
            # Independent FP32 equality of compact/gather and full-width masked maps.
            probe=torch.randn((5,n),device='cuda')
            lhs=torch.nn.functional.linear(probe[:,indices],compact.weight.float(),compact.bias.float())
            rhs=torch.nn.functional.linear(probe,updated.float(),layer.bias.float())
            torch.testing.assert_close(lhs,rhs,rtol=1e-4,atol=1e-4)
            checked=True
            i,name=key.split('.',1);parent,_,leaf=name.rpartition('.')
            owner=model.model.decoder.layers[int(i)].get_submodule(parent) if parent else model.model.decoder.layers[int(i)]
            setattr(owner,leaf,compact)
        else:
            groups,keep=score_and_mask(model,key,h,meta['pairs'][key],count)
            updated=row_ls(w,h,keep);layer.weight.copy_(updated)
            if not verified:
                packed,_=pack(updated.float().cpu().numpy(),groups,allowed=keep.cpu().numpy())
                x=np.random.default_rng(13).normal(size=(n,4)).astype('float32')
                np.testing.assert_allclose(packed.matmul(x),updated.float().cpu().numpy()@x,rtol=3e-4,atol=3e-5)
                verified=True;checked=True
        assert torch.isfinite(updated).all() and torch.all(updated[~keep]==0) and torch.all(keep.sum(1)==count)
        delta=updated.float()-w.float()
        energy=torch.sum((w.float()@h)*w.float()).item();error=torch.sum((delta@h)*delta).item()
        records.append({'key':key,'shape':[m,n],'groups':count,'retained_values':m*count,'compressed':True,
                        'paired_groups':0 if channel else n-count,'singleton_groups':count if channel else 2*count-n,
                        'calibration_local_nmse':error/max(energy,1e-20),'calibration_error':error,'calibration_energy':energy,
                        'mask_sha256':digest_tensor(keep),'effective_weight_sha256':digest_tensor(updated),
                        'reference_execution_checked':checked})
        print('Compressed',key,count,flush=True)
    return records


def slice_model(model,calibration,dimension):
    sys.path.insert(0,str(ROOT/'validation/vendor/slicegpt/src'))
    from slicegpt.adapters.opt_adapter import OPTModelAdapter
    from slicegpt.config import config
    from slicegpt.layernorm_fusion import fuse_modules,replace_layers
    from slicegpt.rotate import rotate_and_slice
    from slicegpt.slicing_scheduler import ConstSlicingScheduler
    config.device=torch.device('cuda');model.config.torch_dtype=torch.float16
    adapter=OPTModelAdapter(model)
    batches=[{'input_ids':x[None,:],'attention_mask':torch.ones_like(x[None,:])} for x in calibration]
    replace_layers(adapter);fuse_modules(adapter)
    rotate_and_slice(adapter,batches,ConstSlicingScheduler(dimension),final_orientation='random')
    shapes={n:list(p.shape) for n,p in model.named_parameters() if p.ndim==2}
    block={n:s for n,s in shapes.items() if '.layers.' in n}
    tiles=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in block.values())
    head=math.ceil(model.lm_head.weight.shape[0]/128)*math.ceil(model.lm_head.weight.shape[1]/128)
    shortcuts=sum(math.ceil(m/128)*math.ceil(n/128) for k,(m,n) in block.items() if 'shortcut' in k)
    return {'shapes':shapes,'tiles':tiles,'shortcut_tiles':shortcuts,'dense_tiles':5184,
            'head_tiles':head,'ideal_block_ratio':5184/tiles,'ideal_decode_with_head_ratio':7542/(tiles+head),
            'claim':'Actual transformed matrices including residual projections. Nominal residual width is not a CC budget.'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--recipe',required=True,choices=['dense','uniform_cc','uniform_channel','tile_family_cc','tile_sensitive_cc','slicegpt','sensitivity'])
    parser.add_argument('--rho',type=float,default=1.)
    parser.add_argument('--dimension',type=int,default=768)
    parser.add_argument('--seed',type=int,default=0)
    args=parser.parse_args()
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    heldout=torch.load(ROOT/hold['token_path'],weights_only=True);assert digest_tensor(heldout)==hold['token_sha256']
    reference=json.loads((ROOT/hold['sample_manifest']).read_text())
    for k in ['document_index','text_sha256']:
        assert not {x[k] for x in info['samples']}&{x[k] for x in reference['samples']}
    texts=pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text'].tolist()
    tokens=tokenizer('\n\n'.join(texts),return_tensors='pt').input_ids
    paths=[Path(__file__),ROOT/'ccpack/moderate.py',ROOT/'ccpack/torch_methods.py',ROOT/'ccpack/core.py',ROOT/'validation/run_opt.py',ROOT/'validation/prepare_phase3.py',ROOT/'validation/phase3_protocol.json']
    rec={'config':vars(args),'started_utc':datetime.now(timezone.utc).isoformat(),
         'calibration_sha256':info['token_sha256'],'validation_sha256':digest_tensor(tokens),'heldout_sha256':hold['token_sha256'],
         'code_sha256':{str(p.relative_to(ROOT)):digest(p) for p in paths},'fine_tuning':False,
         'device':torch.cuda.get_device_name(0),'torch_version':torch.__version__,
         'asset_manifest_sha256':digest(ROOT/'validation/assets_manifest.json'),
         'precision':'FP16 model, FP32 moments and solves, TF32 disabled'}
    for p in paths:
        snapshot=ROOT/'validation/source_snapshots'/(rec['code_sha256'][str(p.relative_to(ROOT))]+p.suffix)
        if not snapshot.exists():snapshot.write_bytes(p.read_bytes())
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval()
        model.config.use_cache=False;rec['dense_parameters']=sum(p.numel() for p in model.parameters())
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        if args.recipe=='slicegpt':
            rec['hardware']=slice_model(model,calibration,args.dimension)
            rec['slicegpt_revision']=json.loads((ROOT/'validation/slice_revision.json').read_text())['revision']
            rec['calibration_convention']='Pinned SliceGPT sequential rotation on common C4, batch one, no head slicing'
        else:
            model.to('cuda')
            if args.recipe!='dense':
                meta,moments=load_cache(args.seed);assert meta['calibration_sha256']==info['token_sha256']
                rec['moment_sha256']=meta['moment_sha256'];rec['ria_partition_manifest_sha256']=digest(DIRECTORY/f'cache_seed{args.seed}.json')
                if args.recipe=='sensitivity':
                    sensitivity(args.seed,model,calibration,meta,moments);print('DONE sensitivity');return
                sens=None
                if args.recipe=='tile_sensitive_cc':
                    sp=DIRECTORY/f'sensitivity_seed{args.seed}.json'
                    s=json.loads(sp.read_text());assert s['moment_sha256']==meta['moment_sha256']
                    sens=s['values'];rec['sensitivity_manifest_sha256']=digest(sp)
                counts=allocation(args.recipe,args.rho,sens)
                rec['allocation']=counts
                rec['layers']=compress(model,counts,meta,moments,args.recipe=='uniform_channel')
                rec['hardware']=work_record(counts,'channel' if args.recipe=='uniform_channel' else 'cc')
                assert rec['hardware']['value_slot_ratio']==args.rho
                rec['calibration_convention']='Frozen pristine-dense inputs for all operators; same moments across CC/channel recipes'
                rec['mean_calibration_local_nmse']=sum(r['calibration_local_nmse'] for r in rec['layers'])/72
                rec['pooled_calibration_local_nmse']=sum(r['calibration_error'] for r in rec['layers'])/sum(r['calibration_energy'] for r in rec['layers'])
        torch.cuda.synchronize();rec['compression_seconds']=time.perf_counter()-start
        rec['parameters']=sum(p.numel() for p in model.parameters());model.to('cuda')
        rec['validation']=evaluate(model,tokens,2048)
        rec['c4_heldout']=evaluate(model,heldout.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        rec['peak_reserved_MiB']=torch.cuda.max_memory_reserved()/2**20
        rec['status']='completed'
        print('RESULT',args.recipe,args.rho,args.dimension,args.seed,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as e:
        rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        if args.recipe!='sensitivity' or rec.get('status')=='failed':
            rec['finished_utc']=datetime.now(timezone.utc).isoformat()
            with (ROOT/'validation/results/phase3.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(rec)+'\n')
    if rec.get('status')!='completed':raise RuntimeError('Phase 3 experiment failed; inspect retained record')


if __name__=='__main__':main()
