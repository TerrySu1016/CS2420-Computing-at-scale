"""Exploratory OPT-350M transfer of the frozen finalist, no retuning."""
import gc,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from ccpack.cheap_selection import parallel_swap_ls,diagonal_obs_mask,choose_pair_basis,PairBasisLinear
from ccpack.group_sparsegpt import group_sparsegpt
from ccpack.conditional_packing import conditional_packing
from ccpack.dual_ls import row_ls_dual
from ccpack.moderate import partial_pairs
from validation.run_direction_a import settings
from validation.run_compaction_followup import hardware
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest


@torch.no_grad()
def build(model,method):
    meta,counts,get_moments,get_pairs=settings('opt350',0,.9)
    details=[];saved={};extra_adds=basis_bits=0
    for i,block in enumerate(model.model.decoder.layers):
        moments=get_moments(i)
        for name,hcpu in moments.items():
            key=f'{i}.{name}';layer=block.get_submodule(name);count=counts[key]
            if count==layer.in_features:continue
            w=layer.weight.detach().clone();h=hcpu.cuda();wr=w.float();hr=h;rotated=None;audit={}
            groups,initial=partial_pairs(w.float().abs()*h.diag().clamp_min(0).sqrt(),get_pairs(i,name),count)
            torch.cuda.synchronize();start=time.perf_counter()
            if method in ['conditional_groups','obs_parallel']:
                updated,keep,groups,initial,audit=conditional_packing(w,h,get_pairs(i,name),count,method)
            elif method=='parallel_all':updated,keep,audit=parallel_swap_ls(w,h,groups,initial,cap=w.shape[1])
            elif method=='pair_basis':
                wr,hr,keep,rotated,audit=choose_pair_basis(w,h,groups);updated=row_ls_dual(wr,hr,keep).to(w.dtype)
                extra_adds+=audit['extra_additions_per_token'];basis_bits+=audit['basis_bits']
            else:
                if method=='score_ls':keep=initial
                elif method=='diagonal_obs':keep=diagonal_obs_mask(w,h,groups)
                elif method=='group_sparsegpt':keep,_=group_sparsegpt(w,h,groups)
                else:raise ValueError(method)
                updated=row_ls_dual(w,h,keep)
            torch.cuda.synchronize();seconds=time.perf_counter()-start
            assert torch.all(keep.sum(1)==count) and torch.all(updated[~keep]==0)
            delta=updated.float()-wr;error=float(((delta@hr)*delta).sum());energy=float(((wr@hr)*wr).sum())
            if rotated is not None:
                parent=block.get_submodule(name.rsplit('.',1)[0]) if '.' in name else block
                setattr(parent,name.rsplit('.',1)[-1],PairBasisLinear(layer,updated,rotated))
            else:layer.weight.copy_(updated)
            details.append({'key':key,'seconds':seconds,'nmse':error/energy,'audit':audit,
                'initial_mask_sha256':digest_tensor(initial),'mask_sha256':digest_tensor(keep)})
            saved[key]={'weights':updated.cpu(),'keep':keep.cpu(),'groups':groups,'rotated':None if rotated is None else rotated.cpu()}
            print('TRANSFER LAYER',method,key,seconds,error/energy,flush=True)
    result=hardware(model,counts,'opt350');result.update(extra_additions_per_token=extra_adds,extra_basis_bits=basis_bits,producer_compaction=False)
    path=CACHE/'cheap_selection'/f'opt350_{method}_rho0.9_seed0.pt'
    if path.exists():raise RuntimeError('Preserve transfer endpoint')
    torch.save(saved,path)
    return details,result,path,meta['calibration_sha256']


launch_path=ROOT/'validation/cheap_finalist_launch.json';launch=json.loads(launch_path.read_text())
for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
ledger=ROOT/'validation/results/cheap_transfer.jsonl'
held=json.loads((ROOT/'validation/phase3_holdout.json').read_text());oldtokens=torch.load(ROOT/held['token_path'],weights_only=True)
assert digest_tensor(oldtokens)==held['token_sha256']
fresh=torch.load(ROOT/launch['confirmation']['token_path'],weights_only=True);assert digest_tensor(fresh)==launch['confirmation']['token_sha256']
torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
for method in ['score_ls',launch['finalist']]:
    config={'model':'opt350','method':method,'seed':0,'rho':.9}
    rows=[json.loads(s) for s in ledger.read_text().splitlines()] if ledger.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in rows):continue
    rec={'config':config,'launch_sha256':digest(launch_path),'exploratory_one_pipeline':True,'started_utc':datetime.now(timezone.utc).isoformat()}
    try:
        torch.manual_seed(0)
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        rec['layers'],rec['hardware'],path,rec['calibration_sha256']=build(model,method)
        rec['compression_seconds']=time.perf_counter()-start;rec['algorithm_seconds']=sum(r['seconds'] for r in rec['layers'])
        rec.update(endpoint_path=str(path.relative_to(ROOT)),endpoint_sha256=digest(path))
        rec['development_c4']=evaluate(model,oldtokens.reshape(1,-1),2048)
        rec['confirmation']=evaluate(model,fresh.reshape(1,-1),2048)
        rec['peak_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed'
        print('TRANSFER RESULT',method,rec['development_c4']['ppl'],rec['confirmation']['ppl'],rec['compression_seconds'],flush=True)
        del model;gc.collect();torch.cuda.empty_cache()
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Failed transfer retained')
