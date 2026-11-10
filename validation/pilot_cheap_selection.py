"""Development-only local layer screen, no PPL selection or test-set access."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.cheap_selection import diagonal_obs_mask,parallel_swap_ls,choose_pair_basis
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE

torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False
launch=json.loads((ROOT/'validation/ls_selection_launch.json').read_text())
meta,moments=load_cache(0)
model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16).eval().cuda()
dest=ROOT/'validation/results/cheap_selection_pilot.jsonl'
if dest.exists():raise RuntimeError('Preserve previous pilot')
for key in ['1.fc2','6.fc2','10.fc2','6.self_attn.q_proj']:
    i,name=key.split('.',1);w=model.model.decoder.layers[int(i)].get_submodule(name).weight.detach()
    h=moments[key].cuda();count=launch['allocations']['0:0.75'][key]
    score=w.float().abs()*h.diag().sqrt();groups,initial=partial_pairs(score,meta['pairs'][key],count)
    if count==w.shape[1]:continue
    for method in ['score_ls','diagonal_obs','parallel64','pair_basis']:
        torch.cuda.synchronize();start=time.perf_counter();audit={}
        if method=='pair_basis':
            wr,hr,keep,rotated,audit=choose_pair_basis(w,h,groups)
            updated=row_ls_dual(wr,hr,keep)
        else:
            wr,hr=w.float(),h
            if method=='parallel64':updated,keep,audit=parallel_swap_ls(w,h,groups,initial)
            else:
                keep=diagonal_obs_mask(w,h,groups) if method=='diagonal_obs' else initial
                updated=row_ls_dual(w,h,keep)
        torch.cuda.synchronize();elapsed=time.perf_counter()-start
        delta=updated.float()-wr;error=float(((delta@hr)*delta).sum());energy=float(((wr@hr)*wr).sum())
        rec={'key':key,'method':method,'seconds':elapsed,'nmse':error/energy,'error':error,'audit':audit}
        with dest.open('a') as f:f.write(json.dumps(rec)+'\n')
        print(json.dumps(rec),flush=True)
