"""One finite new-model matrix; preserve failed attempts and every endpoint."""
import argparse
from datetime import datetime,timezone
import hashlib,json,math,os,signal,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import torch
from cluster.gcp.scale_matrix_methods import METHODS,candidates
from validation.cluster_scale.grouping_pilot import atomic_json
from validation.cluster_scale.methods import decoder_parts
from validation.cluster_scale.pilot import calibrated_layers,evaluate,source_hashes,tensor_digest,tokens_for_run


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--model-index',type=int,choices=(1,3,5,7),required=True)
    p.add_argument('--data-dir',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--methods',nargs='+',choices=METHODS,default=list(METHODS))
    p.add_argument('--seed',type=int,default=11)
    p.add_argument('--budget-seconds',type=int,default=25200)
    args=p.parse_args()
    if args.seed!=11:raise ValueError('A new confirmation seed needs a separate frozen data protocol')
    if len(set(args.methods))!=len(args.methods) or not 300<=args.budget_seconds<=25200:
        raise ValueError('Duplicate methods or invalid finite budget')
    output=Path(args.output);output.mkdir(parents=True,exist_ok=False)
    model_entry=json.loads((ROOT/'validation/cluster_scale/model_catalog.json').read_text())[args.model_index]
    dtype='bfloat16' if model_entry['family']=='qwen2' else 'float16'
    aux={str(x.relative_to(ROOT)):digest(x) for x in [Path(__file__),Path(__file__).with_name('scale_matrix_methods.py')]}
    record=dict(status='running',model=model_entry,config=dict(vars(args),dtype=dtype,samples=128,length=2048),
        source_sha256=source_hashes(),auxiliary_source_sha256=aux,gradient_updates=0,
        stage='new-model development matrix; not independent confirmation',hardware_speedup_measured=False,
        started_utc=datetime.now(timezone.utc).isoformat(),
        methods={m:dict(status='pending',layers=[]) for m in args.methods})
    save=lambda:atomic_json(output/'result.json',record)
    save();started=time.monotonic();deadline=started+args.budget_seconds
    def guard():
        if time.monotonic()>deadline:raise TimeoutError('Application budget exceeded')
    def interrupted(signum,frame):raise RuntimeError(f'Signal {signum}; incomplete endpoint retained')
    signal.signal(signal.SIGTERM,interrupted)
    if hasattr(signal,'SIGALRM'):
        signal.signal(signal.SIGALRM,interrupted);signal.alarm(args.budget_seconds)
    try:
        from transformers import AutoModelForCausalLM,AutoTokenizer
        if not torch.cuda.is_available():raise RuntimeError('CUDA required for new-model quality evaluation')
        torch.set_num_threads(4);torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        torch.cuda.reset_peak_memory_stats()
        load=dict(revision=model_entry['revision'],local_files_only=True)
        tokenizer=AutoTokenizer.from_pretrained(model_entry['model_id'],use_fast=True,**load)
        model=AutoModelForCausalLM.from_pretrained(model_entry['model_id'],torch_dtype=getattr(torch,dtype),
                attn_implementation='eager',**load).eval().cuda()
        model.requires_grad_(False);model.config.use_cache=False
        record.update(gpu=torch.cuda.get_device_name(0),torch=torch.__version__,cuda=torch.version.cuda,
            actual_parameter_count=sum(x.numel() for x in model.parameters()),
            dense_linear_macs_per_token_including_head=sum(x.weight.numel() for x in model.modules() if isinstance(x,torch.nn.Linear)))
        calibration,evaluation,record['data']=tokens_for_run(tokenizer,args.data_dir,args.seed,128,2048)
        record['dense']={d:evaluate(model,v) for d,v in evaluation.items()};save()
        print('DENSE',{d:q['ppl'] for d,q in record['dense'].items()},flush=True)
        for method in args.methods:(output/method).mkdir()
        for index,layer,h,count in calibrated_layers(model,calibration):
            guard();start=time.monotonic()
            for method,fitted,keep,detail in candidates(layer.weight.detach(),h,args.methods,
                    producer_count=2 if model_entry['family']=='qwen2' else 1,batch_rows=4):
                guard();torch.cuda.synchronize()
                detail.update(index=index,shape=list(layer.weight.shape),input_tokens=count,
                    covariance_sha256=tensor_digest(h),mask_sha256=tensor_digest(keep),
                    weight_sha256=tensor_digest(fitted),seconds_since_layer_start=time.monotonic()-start)
                dest=output/method/f'layer-{index}.pt';temp=dest.with_suffix('.tmp')
                torch.save(dict(weight=fitted.cpu(),keep=keep.cpu(),detail=detail),temp);temp.replace(dest)
                detail['endpoint_sha256']=digest(dest)
                record['methods'][method]['layers'].append(detail);save()
                print('LAYER',index,method,detail['calibration_nmse'],flush=True)
        blocks,projection=decoder_parts(model)
        for method in args.methods:
            guard()
            for index,block in enumerate(blocks):
                entry=torch.load(output/method/f'layer-{index}.pt',map_location='cpu',weights_only=True)
                projection(block).weight.data.copy_(entry['weight'])
            endpoint=record['methods'][method]
            endpoint['compressed']={d:evaluate(model,v) for d,v in evaluation.items()}
            endpoint['relative_ppl_increase']={d:math.expm1(q['nll_nats']-record['dense'][d]['nll_nats']) for d,q in endpoint['compressed'].items()}
            endpoint['status']='completed';save()
            print('EVALUATED',method,endpoint['relative_ppl_increase'],flush=True)
        if record['source_sha256']!=source_hashes() or any(digest(ROOT/name)!=v for name,v in aux.items()):
            raise RuntimeError('Source changed during run')
        record['status']='completed'
    except BaseException as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    record.update(seconds=time.monotonic()-started,finished_utc=datetime.now(timezone.utc).isoformat(),
                  peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20 if torch.cuda.is_available() else 0)
    save()
    if hasattr(signal,'SIGALRM'):signal.alarm(0)
    if record['status']!='completed':raise RuntimeError('Incomplete experiment preserved')


if __name__=='__main__':main()
