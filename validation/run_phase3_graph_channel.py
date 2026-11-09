"""Stronger graph-consistent FFN control; explicit phase-3 six-run addendum."""
import argparse
from datetime import datetime,timezone
import json,math
from pathlib import Path
import sys,time,traceback
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from ccpack.torch_methods import channel_ls
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.run_phase3 import load_cache
from validation.prepare_phase3 import digest


@torch.no_grad()
def compress(model,moments,width):
    records=[];f=torch.nn.functional.linear
    for i,block in enumerate(model.model.decoder.layers):
        a,b=block.fc1,block.fc2;w=b.weight.detach().clone();h=moments[f'{i}.fc2'].to('cuda')
        importance=w.float().norm(dim=0)*h.diag().clamp_min(0).sqrt()
        indices=torch.argsort(importance,descending=True,stable=True)[:width]
        recovered=channel_ls(w,h,indices)
        small_a=torch.nn.Linear(a.in_features,width,bias=True,device='cuda',dtype=a.weight.dtype)
        small_b=torch.nn.Linear(width,b.out_features,bias=True,device='cuda',dtype=b.weight.dtype)
        small_a.weight.copy_(a.weight[indices]);small_a.bias.copy_(a.bias[indices])
        small_b.weight.copy_(recovered[:,indices]);small_b.bias.copy_(b.bias)
        probe=torch.randn((8,a.in_features),device='cuda')
        original_hidden=block.activation_fn(f(probe,a.weight.float(),a.bias.float()))
        small_hidden=block.activation_fn(f(probe,small_a.weight.float(),small_a.bias.float()))
        lhs=f(small_hidden,small_b.weight.float(),small_b.bias.float())
        rhs=f(original_hidden,recovered.float(),b.bias.float())
        torch.testing.assert_close(small_hidden,original_hidden[:,indices],rtol=1e-4,atol=1e-4)
        torch.testing.assert_close(lhs,rhs,rtol=1e-4,atol=1e-4)
        block.fc1=small_a.eval();block.fc2=small_b.eval()
        records.append({'block':i,'original_hidden':3072,'retained_hidden':width,
                        'selected_indices_sha256':digest_tensor(indices),
                        'up_weight_sha256':digest_tensor(small_a.weight),'down_weight_sha256':digest_tensor(small_b.weight),
                        'graph_equivalence_checked':True,'fp32_probe_max_abs_error':(lhs-rhs).abs().max().item()})
        print('Shrunk block',i,'FFN width',width,flush=True)
    model.config.ffn_dim=width
    return records


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,required=True)
    parser.add_argument('--rho',type=float,required=True,choices=[.875,.75]);args=parser.parse_args()
    width={.875:2496,.75:1920}[args.rho]
    torch.set_num_threads(4);torch.manual_seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    heldout=torch.load(ROOT/hold['token_path'],weights_only=True)
    assert digest_tensor(heldout)==hold['token_sha256']
    text=pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text'].tolist()
    tokens=tokenizer('\n\n'.join(text),return_tensors='pt').input_ids
    paths=[Path(__file__),ROOT/'ccpack/torch_methods.py',ROOT/'validation/run_phase3.py',ROOT/'validation/run_opt.py',ROOT/'validation/phase3_graph_addendum.json']
    rec={'config':{'recipe':'graph_channel','rho':args.rho,'dimension':width,'seed':args.seed},
         'started_utc':datetime.now(timezone.utc).isoformat(),'calibration_sha256':info['token_sha256'],
         'heldout_sha256':hold['token_sha256'],'validation_sha256':digest_tensor(tokens),
         'code_sha256':{str(p.relative_to(ROOT)):digest(p) for p in paths},'fine_tuning':False,
         'device':torch.cuda.get_device_name(0),'torch_version':torch.__version__,
         'asset_manifest_sha256':digest(ROOT/'validation/assets_manifest.json'),
         'calibration_convention':'Frozen pristine-dense moments, same as phase-3 CC; downstream column norm times activation RMS; anchored shared LS eta .01'}
    for p in paths:
        snapshot=ROOT/'validation/source_snapshots'/(digest(p)+p.suffix)
        if not snapshot.exists():snapshot.write_bytes(p.read_bytes())
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;rec['dense_parameters']=sum(p.numel() for p in model.parameters())
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        meta,moments=load_cache(args.seed);assert meta['calibration_sha256']==info['token_sha256']
        rec['moment_sha256']=meta['moment_sha256'];rec['layers']=compress(model,moments,width)
        torch.cuda.synchronize();rec['compression_seconds']=time.perf_counter()-start
        shapes={n:list(p.shape) for n,p in model.named_parameters() if '.layers.' in n and p.ndim==2}
        tiles=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values())
        values=sum(m*n for m,n in shapes.values());assert values/84934656==args.rho
        assert tiles=={.875:4608,.75:3888}[args.rho]
        rec['hardware']={'shapes':shapes,'tiles':tiles,'dense_tiles':5184,'head_tiles':2358,
                         'value_slot_ratio':values/84934656,'value_bits':16*values,'selector_bits':0,
                         'runtime_gather':False,'ideal_block_ratio':5184/tiles,
                         'ideal_decode_with_head_ratio':7542/(tiles+2358),
                         'claim':'Actual narrowed FFN graph; no per-cell selector or input gather; tile work is not measured latency.'}
        rec['parameters']=sum(p.numel() for p in model.parameters())
        rec['validation']=evaluate(model,tokens,2048)
        rec['c4_heldout']=evaluate(model,heldout.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        rec['status']='completed'
        print('RESULT graph_channel',args.rho,args.seed,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as e:
        rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with (ROOT/'validation/results/phase3_graph_channel.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Graph channel addendum failed')


if __name__=='__main__':main()
