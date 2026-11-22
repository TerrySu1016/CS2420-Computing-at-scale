"""Frozen two-seed CC-versus-coupled-channel replication; no tuning or training."""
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


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--data',required=True)
    parser.add_argument('--output',required=True)
    parser.add_argument('--seed',type=int,choices=(23,37),required=True)
    parser.add_argument('--dense-reference')
    args=parser.parse_args()
    sys.path.insert(0,str(Path(args.source).resolve()))
    from validation.cluster_scale.pilot import calibrated_layers,evaluate,source_hashes,tensor_digest
    from validation.cluster_scale.grouping_pilot import atomic_json
    from validation.cluster_scale.methods import decoder_parts
    from ccpack.nm_assignment import projection_candidates
    from channel_frontier import candidates as channel_candidates
    from transformers import AutoModelForCausalLM,AutoTokenizer
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    data=Path(args.data)
    manifest=json.loads((data/'manifest.json').read_text())
    for name,digest in manifest['files'].items():
        if sha(data/name)!=digest:
            raise RuntimeError('Prepared token file changed')
    catalog=json.loads((Path(args.source)/'validation/cluster_scale/model_catalog.json').read_text())
    selected=catalog[1]
    if manifest['model']!=selected:
        raise RuntimeError('Prepared tokenizer checkpoint differs')
    auxiliary={p.name:sha(p) for p in (Path(__file__),Path(__file__).with_name('channel_frontier.py'))}
    sources=source_hashes()
    methods=('nm_ria_lsa_ls','channel_obs_w8_ls','channel_obs_w16_ls')
    record=dict(status='running',model=selected,config=dict(seed=args.seed,samples=128,length=2048,dtype='float16'),
        source_sha256=sources,auxiliary_source_sha256=auxiliary,data_manifest_sha256=sha(data/'manifest.json'),
        data=manifest,gradient_updates=0,scope='FFN output weights; credit coupled producer compaction to channels',
        hardware_speedup_measured=False,shared_gpu=True,stage='fixed two-seed replication',
        methods={m:dict(status='pending',layers=[]) for m in methods})
    save=lambda:atomic_json(output/'result.json',record)
    save()
    started=time.monotonic()
    def interrupted(signum,frame):
        raise RuntimeError(f'Signal {signum}; preserve incomplete replication')
    signal.signal(signal.SIGTERM,interrupted)
    try:
        torch.set_num_threads(2)
        torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        torch.cuda.reset_peak_memory_stats()
        record['gpu']=torch.cuda.get_device_name(0)
        def tokens(name):
            value=torch.load(data/name,map_location='cpu',weights_only=True)
            if tensor_digest(value)!=manifest['tokens'][name] or value.ndim!=2 or value.shape[1]!=2048:
                raise RuntimeError('Frozen token tensor changed')
            return value
        calibration=tokens(f'calibration-{args.seed}.pt')
        evaluation={d:tokens(d+'.pt') for d in ('c4_confirmation','wikitext_test')}
        # Verify the remote tokenizer against the frozen tokens for a fixed public
        # synthetic string, avoiding reliance on only a model name/cache path.
        tokenizer=AutoTokenizer.from_pretrained(selected['model_id'],revision=selected['revision'],
            local_files_only=True,use_fast=True)
        record['tokenizer_probe']=tokenizer('Column combining for transformers.').input_ids
        if record['tokenizer_probe']!=manifest['tokenizer_probe']:
            raise RuntimeError('Pinned tokenizer probe differs')
        model=AutoModelForCausalLM.from_pretrained(selected['model_id'],revision=selected['revision'],
            local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.requires_grad_(False)
        model.config.use_cache=False
        record['dense_linear_macs_per_token_including_head']=sum(m.weight.numel() for m in model.modules() if isinstance(m,torch.nn.Linear))
        if args.dense_reference:
            previous=json.loads(Path(args.dense_reference).read_text())
            if any(previous[k]!=record[k] for k in ('model','source_sha256','auxiliary_source_sha256','data_manifest_sha256')):
                raise RuntimeError('Incompatible dense-reference reuse')
            if previous['status']!='completed' or previous['config']['dtype']!='float16':
                raise RuntimeError('Dense-reference endpoint incomplete')
            record['dense']=previous['dense']
            record['dense_reference_sha256']=sha(args.dense_reference)
        else:
            record['dense']={d:evaluate(model,v) for d,v in evaluation.items()}
        save()
        print('DENSE',{d:v['ppl'] for d,v in record['dense'].items()},flush=True)
        for method in methods:
            (output/method).mkdir()
        for index,layer,h,count in calibrated_layers(model,calibration):
            def entries():
                yield from projection_candidates(layer.weight.detach(),h,methods=('nm_ria_lsa_ls',),width=4)
                yield from channel_candidates(layer.weight.detach(),h,widths=(8,16))
            for method,fitted,keep,detail in entries():
                detail.update(index=index,shape=list(layer.weight.shape),input_tokens=count,
                    covariance_sha256=tensor_digest(h),mask_sha256=tensor_digest(keep),weight_sha256=tensor_digest(fitted))
                path=output/method/f'layer-{index}.pt'
                torch.save(dict(weight=fitted.cpu(),keep=keep.cpu(),detail=detail),path)
                detail['endpoint_sha256']=sha(path)
                record['methods'][method]['layers'].append(detail)
                save()
            print('LAYER',index,flush=True)
        blocks,projection=decoder_parts(model)
        for method in methods:
            for index,block in enumerate(blocks):
                entry=torch.load(output/method/f'layer-{index}.pt',map_location='cpu')
                projection(block).weight.data.copy_(entry['weight'])
            endpoint=record['methods'][method]
            endpoint['compressed']={d:evaluate(model,v) for d,v in evaluation.items()}
            endpoint['relative_ppl_increase']={d:math.expm1(v['nll_nats']-record['dense'][d]['nll_nats'])
                for d,v in endpoint['compressed'].items()}
            endpoint['status']='completed'
            save()
            print('EVALUATED',method,endpoint['relative_ppl_increase'],flush=True)
        checks={}
        for dataset in evaluation:
            cc=record['methods']['nm_ria_lsa_ls']['compressed'][dataset]['ppl']
            channel=record['methods']['channel_obs_w8_ls']['compressed'][dataset]['ppl']
            checks[dataset]=dict(cc_dense_ratio=cc/record['dense'][dataset]['ppl'],
                cc_matched_channel_ratio=cc/channel,
                quality_passed=cc/record['dense'][dataset]['ppl']<=1.05,matched_advantage_passed=cc/channel<=.99)
        record['seed_gate']=dict(checks=checks,passed=all(c['quality_passed'] and c['matched_advantage_passed'] for c in checks.values()))
        if source_hashes()!=sources or any(sha(Path(__file__).with_name(name))!=digest for name,digest in auxiliary.items()):
            raise RuntimeError('Research source changed during execution')
        record['status']='completed'
    except BaseException as error:
        record.update(status='failed',error=repr(error),traceback=traceback.format_exc())
        traceback.print_exc()
    record.update(seconds=time.monotonic()-started,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
    save()
    if record['status']!='completed':
        raise RuntimeError('Replication incomplete; preserve this attempt')


if __name__=='__main__':
    main()
