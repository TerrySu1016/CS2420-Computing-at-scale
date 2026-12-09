"""Evaluate frozen compressed weights, support ablations and held-out local error."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate


@torch.no_grad()
def local_errors(model,state,heldout):
    accum={name:{'samples':0,'sse_masked':0.,'sse_compensated':0.,'dense_energy':0.} for name in state['weights']}
    layers=model.model.decoder.layers
    handles=[]
    for key in state['weights']:
        i,name=key.split('.',1)
        module=dict(layers[int(i)].named_modules())[name]
        w=module.weight.detach().float()
        keep=state['masks'][key].to('cuda')
        updated=state['weights'][key].to('cuda').float()
        assert torch.all(updated[~keep]==0)
        delta_masked=w*keep-w
        delta_compensated=updated-w
        delta_bias=state.get('biases',{}).get(key)
        delta_bias=delta_bias.to('cuda').float()-module.bias.float() if delta_bias is not None else torch.zeros(w.shape[0],device='cuda')
        def make_hook(key,w,da,db,offset):
            def measure(module,args,output):
                x=args[0].reshape(-1,args[0].shape[-1]).float()
                rec=accum[key]
                rec['samples']+=len(x)
                rec['dense_energy']+=(x@w.T).square().sum().item()
                rec['sse_masked']+=(x@da.T).square().sum().item()
                rec['sse_compensated']+=(x@db.T+offset).square().sum().item()
            return measure
        handles.append(module.register_forward_hook(make_hook(key,w,delta_masked,delta_compensated,delta_bias)))
    try:
        for j,tokens in enumerate(heldout):
            model.model(tokens.unsqueeze(0).to('cuda'),use_cache=False)
            if (j+1)%4==0:print('Local held-out',j+1,'/',len(heldout),flush=True)
    finally:
        for handle in handles:handle.remove()
    for rec in accum.values():
        rec['masked_nmse']=rec['sse_masked']/rec['dense_energy']
        rec['compensated_nmse']=rec['sse_compensated']/rec['dense_energy']
        rec['relative_error_reduction']=1-rec['sse_compensated']/rec['sse_masked']
    return accum


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-name',required=True)
    parser.add_argument('--mode',choices=['masked','compensated','local'],required=True)
    parser.add_argument('--eval-split',choices=['validation','test'],default='validation')
    args=parser.parse_args()
    candidates=[r for r in map(json.loads,(ROOT/'validation/results/phase2_opt125m.jsonl').read_text().splitlines())
                if r['config']['name']==args.source_name and r['status']=='completed']
    if len(candidates)!=1:raise ValueError('Require one unambiguous completed source run')
    source=candidates[0]
    path=ROOT/source['weight_file']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==source['weight_sha256']
    state=torch.load(path,map_location='cpu',weights_only=True)
    assert state['weights'].keys()==state['masks'].keys()
    torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'config':vars(args),
            'source_weight_sha256':source['weight_sha256'],'source_calibration_sha256':source['calibration_sha256'],
            'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        if args.mode=='local':
            _,heldout,info=prepare_tokens(tokenizer,17,16,2048)
            calibration=json.loads((CACHE/'tokens'/f'c4_seed{source["config"]["seed"]}_n128_t2048.json').read_text())
            for key in ['document_index','text_sha256']:
                assert not {x[key] for x in info['samples']} & {x[key] for x in calibration['samples']}
            record['heldout_sha256']=info['token_sha256']
            record['heldout_documents_disjoint']=True
            record['local_errors']=local_errors(model,state,heldout)
            values=list(record['local_errors'].values())
            record['pooled_error_reduction']=1-sum(x['sse_compensated'] for x in values)/sum(x['sse_masked'] for x in values)
            record['scope']='Same fresh dense trajectories, unseen C4 documents; local FP32 operator error only'
        else:
            with torch.no_grad():
                for key,w in state['weights'].items():
                    i,name=key.split('.',1);module=dict(model.model.decoder.layers[int(i)].named_modules())[name]
                    mask=state['masks'][key].to('cuda')
                    assert torch.all(mask.sum(1)==mask.shape[1]//2)
                    if args.mode=='masked':module.weight.mul_(mask)
                    else:
                        module.weight.copy_(w.to('cuda'))
                        if key in state.get('biases',{}):module.bias.copy_(state['biases'][key].to('cuda'))
            text=pd.read_parquet(CACHE/'wikitext2'/(args.eval_split+'.parquet'))['text'].tolist()
            tokens=tokenizer('\n\n'.join(text),return_tensors='pt').input_ids
            record['evaluation_sha256']=digest_tensor(tokens)
            record['eval_split']='WikiText-2 '+args.eval_split
            record.update(evaluate(model,tokens,2048))
        torch.cuda.synchronize();record['seconds']=time.perf_counter()-start
        record['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        record['status']='completed'
        print('RESULT',json.dumps({k:v for k,v in record.items() if k not in ['window_nll','local_errors']}),flush=True)
    except Exception as e:
        record.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        with (ROOT/'validation/results/phase2_saved.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
    if record['status']!='completed':raise RuntimeError('Saved-state experiment failed, see ledger')


if __name__=='__main__':main()
