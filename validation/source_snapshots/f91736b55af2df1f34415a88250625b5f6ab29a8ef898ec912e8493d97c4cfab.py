"""Fair coarse allocation and matched-tile curves; development evidence only."""
import argparse, copy, json, math, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from ccpack.frontier import cc_counts, graph_widths, graph_tiles, tile_cap
from ccpack.moderate import work_record
from ccpack.torch_methods import channel_ls
from validation.run_opt import CACHE, prepare_tokens, digest_tensor, evaluate
from validation.prepare_phase3 import digest
from validation.run_phase3 import load_cache, compress, mean_kl

DIRECTORY=CACHE/'phase4';DIRECTORY.mkdir(exist_ok=True)
LEDGER=ROOT/'validation/results/phase4_curves.jsonl'


@torch.no_grad()
def slice_ffn(block,h,width):
    a,b=block.fc1,block.fc2
    importance=b.weight.float().norm(dim=0)*h.diag().clamp_min(0).sqrt()
    indices=torch.argsort(importance,descending=True,stable=True)[:width]
    recovered=channel_ls(b.weight,h,indices)
    up=torch.nn.Linear(a.in_features,width,bias=True,device='cuda',dtype=a.weight.dtype)
    down=torch.nn.Linear(width,b.out_features,bias=True,device='cuda',dtype=b.weight.dtype)
    up.weight.copy_(a.weight[indices]);up.bias.copy_(a.bias[indices])
    down.weight.copy_(recovered[:,indices]);down.bias.copy_(b.bias)
    probe=torch.arange(4*a.in_features,device='cuda',dtype=torch.float32).reshape(4,-1).sin()
    full_hidden=block.activation_fn(torch.nn.functional.linear(probe,a.weight.float(),a.bias.float()))
    narrow_hidden=block.activation_fn(torch.nn.functional.linear(probe,up.weight.float(),up.bias.float()))
    expected=torch.nn.functional.linear(full_hidden,recovered.float(),b.bias.float())
    observed=torch.nn.functional.linear(narrow_hidden,down.weight.float(),down.bias.float())
    torch.testing.assert_close(narrow_hidden,full_hidden[:,indices],rtol=1e-4,atol=1e-4)
    torch.testing.assert_close(observed,expected,rtol=1e-4,atol=1e-4)
    block.fc1,block.fc2=up.eval(),down.eval()
    return {'width':width,'selected_indices_sha256':digest_tensor(indices),
            'up_weight_sha256':digest_tensor(up.weight),'down_weight_sha256':digest_tensor(down.weight),
            'graph_equivalence_checked':True,'max_abs_error':(observed-expected).abs().max().item()}


@torch.no_grad()
def graph_sensitivity(seed,model,calibration,meta,moments):
    path=DIRECTORY/f'graph_sensitivity_seed{seed}.json'
    if path.exists():
        result=json.loads(path.read_text())
        assert result['moment_sha256']==meta['moment_sha256'] and result['source_sha256']==digest(Path(__file__))
        return result
    inputs=calibration[:4];start=time.perf_counter()
    teacher=[model(ids[None,:].to('cuda'),use_cache=False).logits[0,:-1].detach().cpu() for ids in inputs]
    values={};details=[]
    for i,block in enumerate(model.model.decoder.layers):
        old_a,old_b=block.fc1,block.fc2
        try:
            record=slice_ffn(block,moments[f'{i}.fc2'].to('cuda'),1536)
            raw=mean_kl(model,teacher,inputs);values[str(i)]=max(0.,raw)
            details.append({'block':i,'raw_kl':raw,**record})
        finally:block.fc1,block.fc2=old_a,old_b
        print('Graph sensitivity',i,raw,flush=True)
    result={'seed':seed,'values':values,'details':details,'seconds':time.perf_counter()-start,
            'moment_sha256':meta['moment_sha256'],'calibration_sha256':digest_tensor(calibration),
            'input_sha256':digest_tensor(inputs),'source_sha256':digest(Path(__file__)),
            'definition':'KL(dense || one physically half-width FFN + LS), same four calibration sequences and quadratic allocation rule as CC.'}
    path.write_text(json.dumps(result,indent=2));return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--recipe',choices=['graph_sensitivity','graph_sensitive','cc_fixed','cc_sensitive'],required=True)
    parser.add_argument('--rho',type=float,default=.875);parser.add_argument('--seed',type=int,required=True);args=parser.parse_args()
    cap=tile_cap(args.rho);config={**vars(args),'tile_cap':cap}
    existing=[json.loads(l) for l in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r.get('config')==config and r['status']=='completed' for r in existing):
        print('Already recorded',config);return
    # Exact historical CC recipes use the same moments, masks, solver, data and integer budgets.
    if args.recipe.startswith('cc_') and args.rho in [.875,.75]:
        oldpath=ROOT/'validation/results/phase3.jsonl'
        name={'cc_fixed':'tile_family_cc','cc_sensitive':'tile_sensitive_cc'}[args.recipe]
        old=next(json.loads(l) for l in oldpath.read_text().splitlines() if (lambda r:r['status']=='completed' and r['config']['recipe']==name and r['config']['rho']==args.rho and r['config']['seed']==args.seed)(json.loads(l)))
        rec={'config':config,'status':'completed','record_type':'explicit_historical_reuse',
             'source_ledger_sha256':digest(oldpath),'source_config':old['config'],
             **{k:old[k] for k in ['validation','c4_heldout','hardware','calibration_sha256','heldout_sha256','validation_sha256']}}
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
        print('Reused unchanged phase-3 result',config);return
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
    held=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    c4=torch.load(ROOT/held['token_path'],weights_only=True);assert digest_tensor(c4)==held['token_sha256']
    text=pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text'].tolist()
    wt=tokenizer('\n\n'.join(text),return_tensors='pt').input_ids
    source_paths=[Path(__file__),ROOT/'ccpack/frontier.py',ROOT/'ccpack/torch_methods.py',ROOT/'validation/run_phase3.py',ROOT/'validation/PHASE4_PLAN.md']
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'record_type':'new_development_evaluation',
         'calibration_sha256':info['token_sha256'],'heldout_sha256':held['token_sha256'],'validation_sha256':digest_tensor(wt),
         'code_sha256':{str(p.relative_to(ROOT)):digest(p) for p in source_paths},'no_gradient_retraining':True}
    for p in source_paths:
        out=ROOT/'validation/source_snapshots'/(digest(p)+p.suffix)
        if not out.exists():out.write_bytes(p.read_bytes())
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;meta,moments=load_cache(args.seed)
        assert meta['calibration_sha256']==info['token_sha256']
        rec['moment_sha256']=meta['moment_sha256']
        if args.recipe=='graph_sensitivity':
            graph_sensitivity(args.seed,model,calibration,meta,moments);return
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        if args.recipe=='graph_sensitive':
            sp=DIRECTORY/f'graph_sensitivity_seed{args.seed}.json';sens=json.loads(sp.read_text())
            assert sens['moment_sha256']==meta['moment_sha256']
            widths=graph_widths(cap,sens['values']);rec['allocation']=widths;rec['sensitivity_sha256']=digest(sp)
            rec['layers']=[{'block':i,**slice_ffn(block,moments[f'{i}.fc2'].to('cuda'),widths[i])} for i,block in enumerate(model.model.decoder.layers)]
            shapes={n:list(p.shape) for n,p in model.named_parameters() if '.layers.' in n and p.ndim==2}
            actual=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values())
            assert actual==graph_tiles(widths)==cap
            rec['hardware']={'shapes':shapes,'tiles':actual,'dense_tiles':5184,'head_tiles':2358,
                             'value_slot_ratio':sum(m*n for m,n in shapes.values())/84934656,'runtime_gather':False,
                             'ideal_block_ratio':5184/actual,'ideal_decode_with_head_ratio':7542/(actual+2358)}
        else:
            scores=None
            if args.recipe=='cc_sensitive':
                sp=CACHE/f'phase3/sensitivity_seed{args.seed}.json';sens=json.loads(sp.read_text())
                assert sens['moment_sha256']==meta['moment_sha256'];scores=sens['values'];rec['sensitivity_sha256']=digest(sp)
            counts=cc_counts(cap,scores);rec['allocation']=counts
            rec['layers']=compress(model,counts,meta,moments,False)
            rec['hardware']=work_record(counts,'cc');assert rec['hardware']['tiles']==cap
        torch.cuda.synchronize();rec['compression_seconds']=time.perf_counter()-start
        rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20
        rec['status']='completed';print('RESULT',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as error:
        rec.update(status='failed',error=repr(error),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        if args.recipe!='graph_sensitivity' or rec.get('status')=='failed':
            rec['finished_utc']=datetime.now(timezone.utc).isoformat()
            with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec.get('status')!='completed':raise RuntimeError('Retained failed curve attempt')


if __name__=='__main__':main()
