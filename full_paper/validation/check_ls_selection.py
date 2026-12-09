"""Real-layer numerical/runtime pilot; no downstream task data or tuning."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.moderate import partial_pairs
from ccpack.dual_ls import row_ls_dual
from ccpack.ls_selection import select_with_ls
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE

torch.set_num_threads(4)
torch.backends.cuda.matmul.allow_tf32=False
parser=argparse.ArgumentParser();parser.add_argument('--rows',type=int,default=32)
parser.add_argument('--batch-rows',type=int,default=8);args=parser.parse_args()
meta,moments=load_cache(0)
model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16).eval()
w=model.model.decoder.layers[6].fc2.weight.detach()[:args.rows].to('cuda')
h=moments['6.fc2'].to('cuda')
score=w.float().abs()*h.diag().sqrt()
groups,keep=partial_pairs(score,meta['pairs']['6.fc2'],1536)
baseline,diag=row_ls_dual(w,h,keep,return_diagnostics=True)
torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
selected,audit=select_with_ls(w,h,groups,keep,proposals_per_row=64,passes=1,batch_rows=args.batch_rows)
torch.cuda.synchronize();elapsed=time.perf_counter()-start
updated,diag2=row_ls_dual(w,h,selected,return_diagnostics=True)
lam=.01*h.diag().mean()
def objective(v):
    d=v.float()-w.float()
    return {'reconstruction':float(((d@h)*d).sum()),'anchored':float(((d@h)*d).sum()+lam*d.square().sum())}
result={'layer':'6.fc2','output_rows':args.rows,'input_columns':3072,'retained_columns':1536,
        'search_seconds':elapsed,'estimated_768_row_seconds':elapsed*768/args.rows,
        'peak_MiB':torch.cuda.max_memory_allocated()/2**20,
        'baseline':objective(baseline),'search':objective(updated),'audit':audit,
        'baseline_solver':diag,'search_solver':diag2}
assert result['search']['anchored']<=result['baseline']['anchored']*1.0001
(ROOT/f'validation/results/ls_selection_pilot_rows{args.rows}_batch{args.batch_rows}.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k!='audit'},indent=2),flush=True)
print('changed',audit['changed_choices'],'rollbacks',audit['numerical_rollback_rows'],flush=True)
