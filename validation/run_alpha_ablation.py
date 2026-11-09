"""Fixed-allocation alpha sweep: four new runs plus two explicit alpha-2 references."""
import argparse,json,math,sys,time,traceback
from collections import Counter
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.frontier import cc_counts,tile_cap
from ccpack.moderate import work_record
from ccpack.mway import partial_mway
from ccpack.torch_methods import row_ls,ria_groups
from ccpack.core import pack
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.run_phase3 import load_cache,module
from validation.provenance import snapshot
LEDGER=ROOT/'validation/results/alpha_ablation.jsonl'

@torch.no_grad()
def main():
    p=argparse.ArgumentParser();p.add_argument('--alpha',type=int,choices=[2,4,8],required=True);p.add_argument('--rho',type=float,choices=[.875,.75],required=True);a=p.parse_args()
    config={**vars(a),'seed':0,'allocation':'frozen alpha-2 sensitivity allocation'}
    if LEDGER.exists() and any(r['config']==config and r['status']=='completed' for r in map(json.loads,LEDGER.read_text().splitlines())):return
    if a.alpha==2:
        oldpath=ROOT/'validation/results/phase3.jsonl';old=next(r for r in map(json.loads,oldpath.read_text().splitlines()) if r['status']=='completed' and r['config']['recipe']=='tile_sensitive_cc' and r['config']['seed']==0 and r['config']['rho']==a.rho)
        rec={'config':config,'status':'completed','record_type':'explicit_historical_reuse','source_ledger_sha256':digest(oldpath),'source_config':old['config'],
             **{k:old[k] for k in ['validation','c4_heldout','hardware','calibration_sha256','heldout_sha256','validation_sha256']}}
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
        print('Referenced historical alpha-2',a.rho,flush=True);return
    torch.set_num_threads(4);torch.manual_seed(0);torch.backends.cuda.matmul.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    held=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/held['token_path'],weights_only=True)
    meta,moments=load_cache(0);sens=json.loads((CACHE/'phase3/sensitivity_seed0.json').read_text());assert sens['moment_sha256']==meta['moment_sha256']
    counts=cc_counts(tile_cap(a.rho),sens['values'])
    rec={'config':config,'record_type':'new_development_evaluation','allocation':counts,'started_utc':datetime.now(timezone.utc).isoformat(),
         'calibration_sha256':meta['calibration_sha256'],'moment_sha256':meta['moment_sha256'],'validation_sha256':digest_tensor(wt),'heldout_sha256':digest_tensor(c4),
         'source_sha256':snapshot([Path(__file__),ROOT/'ccpack/mway.py',ROOT/'ccpack/torch_methods.py',ROOT/'validation/ALPHA_ABLATION_PROTOCOL.md'])}
    directory=CACHE/f'phase4_alpha/a{a.alpha}_seed0';directory.mkdir(parents=True,exist_ok=True)
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter();details=[];selector_min=0;selector_uniform=0;flags=0;verified=False
        for key,count in counts.items():
            layer=module(model,key);w=layer.weight.detach();m,n=w.shape
            if count==n:continue
            h=moments[key].to('cuda');score=w.float().abs()*h.diag().clamp_min(0).sqrt();path=directory/(key+'.json')
            if path.exists():
                cache=json.loads(path.read_text());assert cache['moment_sha256']==meta['moment_sha256'];partition=cache['partition']
            else:
                part_start=time.perf_counter();partition,_=ria_groups(score,a.alpha,name=key,fast=False,lsa=True)
                cache={'partition':partition,'moment_sha256':meta['moment_sha256'],'seconds':time.perf_counter()-part_start};path.write_text(json.dumps(cache))
            groups,keep=partial_mway(score,partition,count);updated=row_ls(w,h,keep)
            assert torch.isfinite(updated).all() and torch.all(updated[~keep]==0)
            if not verified:
                packed,_=pack(updated.float().cpu().numpy(),groups,allowed=keep.cpu().numpy());x=np.random.default_rng(13).normal(size=(n,4)).astype('float32')
                np.testing.assert_allclose(packed.matmul(x),updated.float().cpu().numpy()@x,rtol=3e-4,atol=3e-5);verified=True
            histogram=Counter(map(len,groups));bits=m*sum(math.ceil(math.log2(len(g))) for g in groups)
            selector_min+=bits;selector_uniform+=m*count*int(math.log2(a.alpha));flags+=count*int(math.log2(a.alpha))
            layer.weight.copy_(updated);details.append({'key':key,'group_sizes':dict(histogram),'groups':groups,'selector_bits_minimum':bits,
                 'mask_sha256':digest_tensor(keep),'weight_sha256':digest_tensor(updated),'partition_sha256':digest(path)})
            print('Alpha compression',a.alpha,key,count,flush=True)
        rec['compression_seconds']=time.perf_counter()-start;rec['layers']=details;rec['hardware']=work_record(counts,'cc')
        hw=rec['hardware'];hw.update(selector_bits=selector_min,selector_bits_uniform_compressed_ops=selector_uniform,group_size_flag_bits=flags)
        hw['encoding_ratio_excluding_alignment']=(hw['value_bits']+selector_min+hw['map_bits']+flags)/(16*84934656)
        rec['validation']=evaluate(model,wt,2048);rec['c4_heldout']=evaluate(model,c4.reshape(1,-1),2048)
        rec['peak_allocated_MiB']=torch.cuda.max_memory_allocated()/2**20;rec['status']='completed';rec['reference_execution_checked']=verified
        print('RESULT',a.alpha,a.rho,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed alpha run')

if __name__=='__main__':main()
