"""Prespecified development cap sweep, same four pilot matrices, no PPL."""
import json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.cheap_selection import parallel_swap_ls
from ccpack.group_sparsegpt import group_sparsegpt
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE
torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False
launch=json.loads((ROOT/'validation/ls_selection_launch.json').read_text());meta,moments=load_cache(0)
model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16).eval().cuda()
dest=ROOT/'validation/results/parallel_caps_pilot.jsonl'
if dest.exists():raise RuntimeError('Preserve existing pilot')
for key in ['1.fc2','6.fc2','10.fc2','6.self_attn.q_proj']:
    i,name=key.split('.',1);w=model.model.decoder.layers[int(i)].get_submodule(name).weight.detach()
    h=moments[key].cuda();count=launch['allocations']['0:0.75'][key]
    groups,initial=partial_pairs(w.float().abs()*h.diag().sqrt(),meta['pairs'][key],count)
    for method in ['parallel256','parallel_all','group_sparsegpt']:
        torch.cuda.synchronize();start=time.perf_counter()
        if method=='group_sparsegpt':
            keep,_=group_sparsegpt(w,h,groups);updated=row_ls_dual(w,h,keep);audit={}
        else:updated,keep,audit=parallel_swap_ls(w,h,groups,initial,cap=256 if method=='parallel256' else w.shape[1])
        torch.cuda.synchronize();seconds=time.perf_counter()-start
        delta=updated.float()-w.float();error=float(((delta@h)*delta).sum())
        rec={'key':key,'method':method,'seconds':seconds,'error':error,'audit':audit}
        with dest.open('a') as f:f.write(json.dumps(rec)+'\n')
        print(json.dumps(rec),flush=True)
