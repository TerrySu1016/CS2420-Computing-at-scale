"""Physically shrink FFN hidden channels at the same total tile budget as CC."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from ccpack.torch_methods import channel_ls
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.run_g2 import initial_inputs


@torch.no_grad()
def compress(model,calibration):
    inputs,mask=initial_inputs(model,calibration);outputs=torch.empty_like(inputs)
    records=[]
    for bi,block in enumerate(model.model.decoder.layers):
        fc1,fc2=block.fc1,block.fc2;n=fc2.in_features;k=3*n//4
        h=torch.zeros((n,n),device='cuda');count=0
        def collect(module,args,out):
            nonlocal count
            x=args[0].reshape(-1,n).float();h.addmm_(x.T,x);count+=len(x)
        handle=fc2.register_forward_hook(collect)
        try:
            for j in range(len(inputs)):block(inputs[j:j+1],attention_mask=mask)
        finally:handle.remove()
        h/=count;w=fc2.weight.detach().clone()
        importance=w.float().norm(dim=0)*h.diag().clamp_min(0).sqrt()
        indices=torch.argsort(importance,descending=True,stable=True)[:k]
        recovered=channel_ls(w,h,indices)
        a=torch.nn.Linear(fc1.in_features,k,bias=fc1.bias is not None,device='cuda',dtype=fc1.weight.dtype)
        b=torch.nn.Linear(k,fc2.out_features,bias=fc2.bias is not None,device='cuda',dtype=fc2.weight.dtype)
        a.weight.copy_(fc1.weight[indices]);b.weight.copy_(recovered[:,indices])
        if a.bias is not None:a.bias.copy_(fc1.bias[indices])
        if b.bias is not None:b.bias.copy_(fc2.bias)
        # The graph-sliced pair equals its masked/full-width affine operators.
        probe=inputs[:1,:8]
        original_hidden=block.activation_fn(fc1(probe))
        sliced_hidden=block.activation_fn(a(probe))
        torch.testing.assert_close(sliced_hidden,original_hidden[...,indices],rtol=.003,atol=.003)
        lhs=b(sliced_hidden).float()
        rhs=torch.nn.functional.linear(original_hidden,recovered,fc2.bias).float()
        fp16_drift=(lhs-rhs).abs().max().item()
        # Distinct FP16 GEMM shapes can choose different accumulation paths.
        # Check the graph identity independently in FP32, and log FP16 drift.
        f=torch.nn.functional.linear
        full32=block.activation_fn(f(probe.float(),fc1.weight.float(),fc1.bias.float()))
        small32=block.activation_fn(f(probe.float(),a.weight.float(),a.bias.float()))
        lhs32=f(small32,b.weight.float(),b.bias.float())
        rhs32=f(full32,recovered.float(),fc2.bias.float())
        torch.testing.assert_close(lhs32,rhs32,rtol=1e-4,atol=1e-4)
        block.fc1=a.eval();block.fc2=b.eval()
        delta=recovered.float()-w.float()
        records.append({'block':bi,'retained_hidden':k,'original_hidden':n,
                        'calibration_local_nmse':(torch.sum((delta@h)*delta)/torch.sum((w.float()@h)*w.float()).clamp_min(1e-20)).item(),
                        'graph_equivalence_checked':True,'fp16_probe_max_abs_drift':fp16_drift,
                        'fp32_probe_max_abs_error':(lhs32-rhs32).abs().max().item()})
        for j in range(len(inputs)):outputs[j]=block(inputs[j:j+1],attention_mask=mask)[0][0]
        inputs,outputs=outputs,inputs
        print('Shrunk block',bi,'FFN width',k,flush=True)
    model.config.ffn_dim=3*model.config.ffn_dim//4
    return records


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,default=0);parser.add_argument('--eval-split',choices=['validation','test'],default='validation');args=parser.parse_args()
    torch.set_num_threads(4);torch.manual_seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    text=pd.read_parquet(CACHE/'wikitext2'/(args.eval_split+'.parquet'))['text'].tolist();tokens=tokenizer('\n\n'.join(text),return_tensors='pt').input_ids
    rec={'started_utc':datetime.now(timezone.utc).isoformat(),'config':vars(args),'method':'graph_sliced_ffn75_shared_ls',
         'calibration_sha256':info['token_sha256'],'evaluation_sha256':digest_tensor(tokens),'eval_split':'WikiText-2 '+args.eval_split,
         'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
        before=sum(p.numel() for p in model.parameters());torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        rec['layers']=compress(model,calibration);torch.cuda.synchronize();rec['compression_seconds']=time.perf_counter()-start
        rec['original_parameters']=before;rec['parameters']=sum(p.numel() for p in model.parameters())
        tiles=sum(math.ceil(m.out_features/128)*math.ceil(m.in_features/128) for block in model.model.decoder.layers for m in block.modules() if isinstance(m,torch.nn.Linear))
        assert tiles==4320
        rec['hardware']={'dense_tiles':5184,'actual_shrunk_tiles':tiles,'ideal_tile_speedup':5184/tiles,'selector_bits':0,'ffn_width':2304}
        rec.update(evaluate(model,tokens,2048));rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        rec['status']='completed';print('RESULT',json.dumps({k:v for k,v in rec.items() if k not in ['layers','window_nll']}),flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with (ROOT/'validation/results/phase2_channel.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Channel control failed')


if __name__=='__main__':main()
