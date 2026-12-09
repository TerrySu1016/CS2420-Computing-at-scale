"""Fixed-global-support comparison of established bias/affine recovery controls."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.run_g2 import initial_inputs
from ccpack.affine import affine_row_ls


@torch.no_grad()
def compress(model,calibration,state,mode):
    inputs,mask=initial_inputs(model,calibration);outputs=torch.empty_like(inputs)
    weights={};biases={};layers=[]
    for i,block in enumerate(model.model.decoder.layers):
        key=f'{i}.fc2';module=block.fc2
        h=torch.zeros((module.in_features,)*2,device='cuda');mu=torch.zeros(module.in_features,device='cuda');count=0
        def hook(m,args,out):
            nonlocal count
            x=args[0].reshape(-1,args[0].shape[-1]).float()
            h.addmm_(x.T,x);mu.add_(x.sum(0));count+=len(x)
        handle=module.register_forward_hook(hook)
        try:
            for j in range(len(inputs)):block(inputs[j:j+1],attention_mask=mask)
        finally:handle.remove()
        h/=count;mu/=count
        w=module.weight.detach().clone();b=module.bias.detach().clone();keep=state['masks'][key].to('cuda')
        assert torch.all(keep.sum(1)==w.shape[1]//2)
        if mode=='mean_bias_only':
            updated=w*keep;offset=(b.float()+(w.float()-updated.float())@mu).to(b.dtype)
        else:updated,offset=affine_row_ls(w,b,h,mu,keep)
        assert torch.isfinite(updated).all() and torch.isfinite(offset).all() and torch.all(updated[~keep]==0)
        module.weight.copy_(updated);module.bias.copy_(offset)
        weights[key]=updated.cpu();biases[key]=offset.cpu()
        layers.append({'block':i,'mask_unchanged':True,'bias_delta_norm':(offset.float()-b.float()).norm().item()})
        for j in range(len(inputs)):outputs[j]=block(inputs[j:j+1],attention_mask=mask)[0][0]
        inputs,outputs=outputs,inputs
        print('Compressed',key,mode,flush=True)
    return {'weights':weights,'biases':biases,'masks':state['masks']},layers


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-name',default='fc2_ria')
    parser.add_argument('--mode',choices=['mean_bias_only','affine_ls'],required=True)
    parser.add_argument('--name',required=True);args=parser.parse_args()
    ledger=ROOT/'validation/results/phase2_opt125m.jsonl'
    sources=[r for r in map(json.loads,ledger.read_text().splitlines()) if r['status']=='completed' and r['config']['name']==args.source_name]
    assert len(sources)==1;source=sources[0];seed=source['config']['seed']
    state_path=ROOT/source['weight_file'];assert hashlib.sha256(state_path.read_bytes()).hexdigest()==source['weight_sha256']
    state=torch.load(state_path,map_location='cpu',weights_only=True)
    assert set(state['weights'])=={f'{i}.fc2' for i in range(12)}
    torch.set_num_threads(4);torch.manual_seed(seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    _,calibration,info=prepare_tokens(tokenizer,seed,128,2048)
    texts=pd.read_parquet(CACHE/'wikitext2'/'validation.parquet')['text'].tolist()
    tokens=tokenizer('\n\n'.join(texts),return_tensors='pt').input_ids
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'config':{'name':args.name,'seed':seed,'grouping':'frozen_ria','compensation':args.mode,'source_name':args.source_name},
            'source_weight_sha256':source['weight_sha256'],'calibration_sha256':info['token_sha256'],'evaluation_sha256':digest_tensor(tokens),
            'eval_split':'WikiText-2 validation','hardware':source['hardware'],'allocation':source['allocation'],
            'code_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'ccpack/affine.py']}}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        new_state,records=compress(model,calibration,state,args.mode)
        torch.cuda.synchronize();record['compression_seconds']=time.perf_counter()-start
        structural_keys={'block','matrix','shape','groups','retained_count','compressed','max_group_size'}
        record['layers']=[{k:v for k,v in layer.items() if k in structural_keys} for layer in source['layers']]
        record['fixed_mask_compensation']=records
        record.update(evaluate(model,tokens,2048))
        record['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        path=CACHE/'phase2'/(args.name+'.pt')
        if path.exists():raise FileExistsError(path)
        torch.save(new_state,path);record['weight_file']=str(path.relative_to(ROOT));record['weight_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
        record['status']='completed'
        print('RESULT',json.dumps({k:v for k,v in record.items() if k not in ['layers','fixed_mask_compensation','allocation','window_nll']}),flush=True)
    except Exception as e:record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
    if record['status']!='completed':raise RuntimeError('Affine-control run failed')


if __name__=='__main__':main()
