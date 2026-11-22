"""Additional structural budgets using the immutable scale worker's primitives."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import signal
import sys
import time
import traceback
import torch


@torch.no_grad()
def candidates(weight, covariance, widths=(16,32)):
    w,h=weight.float(),covariance.float()
    a=h.clone()
    a.diagonal().add_(.01*h.diag().mean())
    inverse=torch.cholesky_inverse(torch.linalg.cholesky(a))
    order=(w.square()/inverse.diag()).sum(0).argsort(stable=True)
    for width in widths:
        if w.shape[1]%width:
            raise ValueError('Unrepresentable declared channel fraction')
        removed=order[:w.shape[1]//width]
        sub=inverse[removed[:,None],removed[None,:]]
        z=torch.cholesky_solve(w[:,removed].T,torch.linalg.cholesky(sub))
        fitted=w-z.T@inverse[removed]
        fitted[:,removed]=0
        fitted=fitted.to(weight.dtype)
        keep=torch.ones_like(w,dtype=torch.bool)
        keep[:,removed]=False
        if not torch.isfinite(fitted).all() or not torch.all(fitted[~keep]==0):
            raise FloatingPointError('Invalid structural endpoint')
        delta=fitted.float()-w
        yield f'channel_obs_w{width}_ls',fitted,keep,dict(width=width,fits=1,
            removed_columns=removed.tolist(),retained_per_row=w.shape[1]-len(removed),
            calibration_nmse=float(((delta@h)*delta).sum()/((w@h)*w).sum().clamp_min(1e-20)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--data-dir',required=True)
    parser.add_argument('--output',required=True)
    parser.add_argument('--model-index',type=int,choices=[0,1,2],required=True)
    args=parser.parse_args()
    root=Path(args.source).resolve()
    sys.path.insert(0,str(root))
    from validation.cluster_scale.pilot import calibrated_layers,evaluate,source_hashes,tokens_for_run,tensor_digest
    from validation.cluster_scale.grouping_pilot import atomic_json
    from validation.cluster_scale.methods import decoder_parts
    from transformers import AutoModelForCausalLM,AutoTokenizer
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    selected=json.loads((root/'validation/cluster_scale/model_catalog.json').read_text())[args.model_index]
    sources=source_hashes()
    auxiliary_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    methods=['channel_obs_w16_ls','channel_obs_w32_ls']
    for method in methods:
        (output/method).mkdir()
    record=dict(status='running',model=selected,source_sha256=sources,
        auxiliary_source_sha256={Path(__file__).name:auxiliary_hash},
        config=dict(vars(args),seed=11,samples=128,length=2048,dtype='float16',widths=[16,32],smoke=False),
        stage='development quality frontier; not confirmation',scope='coupled FFN channel control; numerical dense-mask reference',
        gradient_updates=0,hardware_speedup_measured=False,shared_gpu=True,
        methods={m:dict(status='pending',layers=[]) for m in methods})
    save=lambda:atomic_json(output/'result.json',record)
    save()
    started=time.monotonic()
    def interrupted(signum,frame):
        raise RuntimeError(f'Signal {signum}; endpoint incomplete')
    signal.signal(signal.SIGTERM,interrupted)
    try:
        torch.set_num_threads(4)
        torch.manual_seed(11)
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        torch.cuda.reset_peak_memory_stats()
        record['gpu']=torch.cuda.get_device_name(0)
        load=dict(revision=selected['revision'],local_files_only=True)
        tokenizer=AutoTokenizer.from_pretrained(selected['model_id'],use_fast=True,**load)
        model=AutoModelForCausalLM.from_pretrained(selected['model_id'],torch_dtype=torch.float16,
            attn_implementation='eager',**load).eval().cuda()
        model.requires_grad_(False)
        model.config.use_cache=False
        record['dense_linear_macs_per_token_including_head']=sum(
            m.weight.numel() for m in model.modules() if isinstance(m,torch.nn.Linear))
        calibration,evaluation,record['data']=tokens_for_run(tokenizer,args.data_dir,11,128,2048)
        record['dense']={d:evaluate(model,v) for d,v in evaluation.items()}
        save()
        for index,layer,h,count in calibrated_layers(model,calibration):
            for method,fitted,keep,detail in candidates(layer.weight.detach(),h):
                detail.update(index=index,shape=list(layer.weight.shape),input_tokens=count,
                    covariance_sha256=tensor_digest(h),mask_sha256=tensor_digest(keep),weight_sha256=tensor_digest(fitted))
                target=output/method/f'layer-{index}.pt'
                torch.save(dict(weight=fitted.cpu(),keep=keep.cpu(),detail=detail),target)
                detail['endpoint_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
                record['methods'][method]['layers'].append(detail)
                save()
            print('LAYER',index,flush=True)
        blocks,projection=decoder_parts(model)
        for method in methods:
            for index,block in enumerate(blocks):
                endpoint=torch.load(output/method/f'layer-{index}.pt',map_location='cpu')
                projection(block).weight.data.copy_(endpoint['weight'])
            entry=record['methods'][method]
            entry['compressed']={d:evaluate(model,v) for d,v in evaluation.items()}
            entry['relative_ppl_increase']={d:math.expm1(v['nll_nats']-record['dense'][d]['nll_nats'])
                for d,v in entry['compressed'].items()}
            entry['coupled_macs_saved_per_token']=2*sum(a['shape'][0]*len(a['removed_columns']) for a in entry['layers'])
            entry['status']='completed'
            save()
            print('EVALUATED',method,entry['relative_ppl_increase'],flush=True)
        if source_hashes()!=sources or hashlib.sha256(Path(__file__).read_bytes()).hexdigest()!=auxiliary_hash:
            raise RuntimeError('Sources changed')
        record['status']='completed'
    except BaseException as error:
        record.update(status='failed',error=repr(error),traceback=traceback.format_exc())
        traceback.print_exc()
    record.update(seconds=time.monotonic()-started,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
    save()
    if record['status']!='completed':
        raise RuntimeError('Preserve incomplete frontier')


if __name__=='__main__':
    main()
