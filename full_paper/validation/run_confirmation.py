"""New seeds and genuinely new C4 documents for the frozen primary comparison."""
import argparse,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.run_phase3 import load_cache,compress,sensitivity
from validation.run_phase4_curves import graph_sensitivity,slice_ffn
from validation.provenance import snapshot
from ccpack.frontier import cc_counts,graph_widths,tile_cap
LEDGER=ROOT/'validation/results/phase4_confirmation.jsonl'

@torch.no_grad()
def main():
    p=argparse.ArgumentParser();p.add_argument('--recipe',choices=['dense','prepare','cc_sensitive','graph_sensitive'],required=True);p.add_argument('--seed',type=int,default=3);a=p.parse_args()
    selection_path=ROOT/'validation/phase4_confirmation_choices.json';selection=json.loads(selection_path.read_text());assert a.seed in [3,4]
    rho=1. if a.recipe in ['dense','prepare'] else selection['choices'][a.recipe]['nominal_ratio'];config={'recipe':a.recipe,'seed':a.seed,'rho':rho}
    if LEDGER.exists() and any(r['config']==config and r['status']=='completed' for r in map(json.loads,LEDGER.read_text().splitlines())):return
    hold=ROOT/'validation/phase4_confirmation.json';assert digest(hold)==selection['confirmation_manifest_sha256'];info=json.loads(hold.read_text())
    torch.set_num_threads(4);torch.manual_seed(a.seed);np.random.seed(a.seed);torch.backends.cuda.matmul.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    _,cal,calinfo=prepare_tokens(tokenizer,a.seed,128,2048)
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
    if a.recipe=='prepare':
        meta,moments=load_cache(a.seed)
        sensitivity(a.seed,model,cal,meta,moments);graph_sensitivity(a.seed,model,cal,meta,moments);return
    rec={'config':config,'confirmation_choices_sha256':digest(selection_path),'calibration_sha256':calinfo['token_sha256'],
         'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot([Path(__file__),ROOT/'validation/run_phase3.py',ROOT/'validation/run_phase4_curves.py',ROOT/'ccpack/frontier.py'])}
    try:
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        if a.recipe!='dense' and rho<1:
            meta,moments=load_cache(a.seed);cap=tile_cap(rho);rec['moment_sha256']=meta['moment_sha256']
            if a.recipe=='cc_sensitive':
                sp=CACHE/f'phase3/sensitivity_seed{a.seed}.json';scores=json.loads(sp.read_text())['values']
                counts=cc_counts(cap,scores);rec['layers']=compress(model,counts,meta,moments,False);rec['allocation']=counts
            else:
                sp=CACHE/f'phase4/graph_sensitivity_seed{a.seed}.json';scores=json.loads(sp.read_text())['values'];widths=graph_widths(cap,scores)
                rec['layers']=[{'block':i,**slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),widths[i])} for i,b in enumerate(model.model.decoder.layers)];rec['allocation']=widths
            rec['sensitivity_sha256']=digest(sp);rec['tiles']=cap
        else:rec['tiles']=5184
        rec['compression_seconds']=time.perf_counter()-start
        c4=torch.load(ROOT/info['token_path'],weights_only=True);assert digest_tensor(c4)==info['token_sha256']
        rec['c4_confirmation']=evaluate(model,c4.reshape(1,-1),2048);rec['c4_confirmation_sha256']=info['token_sha256']
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        rec['wt_secondary']=evaluate(model,wt,2048);rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed'
        print('CONFIRMATION RESULT',config,rec['c4_confirmation']['ppl'],rec['wt_secondary']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed confirmation attempt')

if __name__=='__main__':main()
