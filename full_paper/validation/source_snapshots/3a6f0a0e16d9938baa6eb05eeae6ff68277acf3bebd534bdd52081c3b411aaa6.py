"""Existing fine-grid graph allocation at the exact D direct-area budgets."""
import argparse,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np,pandas as pd
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.frontier import graph_widths,graph_tiles
from validation.run_phase3 import load_cache
from validation.run_phase4_curves import graph_sensitivity,slice_ffn
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.prepare_phase3 import digest
LAUNCH=ROOT/'validation/direction_d_fine_graph_launch.json'
LEDGER=ROOT/'validation/results/direction_d_fine_graph.jsonl'

@torch.no_grad()
def main():
    p=argparse.ArgumentParser();p.add_argument('--rho',type=float,required=True);p.add_argument('--seed',type=int,default=0);args=p.parse_args()
    config=vars(args);launch=json.loads(LAUNCH.read_text());assert config in launch['plans']
    for name,h in launch['source_sha256'].items():assert digest(ROOT/name)==h,name
    old=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in old):return
    torch.set_num_threads(4);torch.manual_seed(args.seed);np.random.seed(args.seed)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':launch['source_sha256'],
         'launch_sha256':digest(LAUNCH),'development_only':True}
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
        _,calib,info=prepare_tokens(tokenizer,args.seed,128,2048)
        meta,moments=load_cache(args.seed);assert digest_tensor(calib)==meta['calibration_sha256']
        sensitivity=graph_sensitivity(args.seed,model,calib,meta,moments)
        cap=12*math.floor((args.rho*7542-2358)/12+1e-9)
        widths=graph_widths(cap,sensitivity['values']);assert graph_tiles(widths)==cap
        details=[];start=time.perf_counter();torch.cuda.reset_peak_memory_stats()
        for i,b in enumerate(model.model.decoder.layers):
            if widths[i]<3072:details.append({'block':i,**slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),widths[i])})
        actual=sum(math.ceil(m.weight.shape[0]/128)*math.ceil(m.weight.shape[1]/128)
                   for b in model.model.decoder.layers for m in b.modules() if isinstance(m,torch.nn.Linear))
        assert actual==cap
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        held=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/held['token_path'],weights_only=True)
        rec.update(allocation=widths,layers=details,calibration_sha256=info['token_sha256'],
                   validation_sha256=digest_tensor(wt),heldout_sha256=digest_tensor(c4),
                   hardware={'tiles':actual,'linear_total_tiles':actual+2358,'area_ratio':1.,'area_adjusted_tiles':actual+2358})
        rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        rec.update(status='completed',seconds=time.perf_counter()-start,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        print('FINE GRAPH',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained fine-graph execution failure')

if __name__=='__main__':main()
