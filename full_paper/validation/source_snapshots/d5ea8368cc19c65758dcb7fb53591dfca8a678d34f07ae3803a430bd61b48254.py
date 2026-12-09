"""Full official zero-shot tasks for preregistered OPT-125M development recipes."""
import argparse,json,random,sys,time,traceback
import importlib.metadata
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from lm_eval import simple_evaluate
from lm_eval.models.huggingface import HFLM
from validation.prepare_lmeval_tasks import get_tasks
from validation.run_opt import CACHE
from validation.prepare_phase3 import digest
from validation.run_phase3 import load_cache,compress
from validation.run_phase4_curves import slice_ffn
from ccpack.frontier import cc_counts,graph_widths,tile_cap
from validation.provenance import snapshot

def serialize(value):
    if isinstance(value,np.generic):return value.item()
    if isinstance(value,np.ndarray):return value.tolist()
    if isinstance(value,(torch.dtype,torch.device)):return str(value)
    if callable(value):return value.__module__+'.'+value.__name__
    if isinstance(value,Path):return str(value)
    raise TypeError(type(value).__name__)

def main():
    p=argparse.ArgumentParser();p.add_argument('--recipe',choices=['dense','cc_sensitive','graph_sensitive'],required=True);p.add_argument('--rho',type=float,default=1.);a=p.parse_args()
    out=ROOT/'validation/results/lmeval';out.mkdir(exist_ok=True)
    path=out/f'{a.recipe}_rho{a.rho}_seed0.json'
    if path.exists():assert json.loads(path.read_text())['status']=='completed';return
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);random.seed(0);torch.backends.cuda.matmul.allow_tf32=False
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',torch_dtype=torch.float16,local_files_only=True,attn_implementation='eager').eval().to('cuda');model.config.use_cache=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',use_fast=False,local_files_only=True)
    rec={'config':vars(a),'seed':0,'started_utc':datetime.now(timezone.utc).isoformat(),'task_manifest_sha256':digest(ROOT/'validation/lmeval_task_manifest.json'),
         'source_sha256':snapshot([Path(__file__),ROOT/'validation/prepare_lmeval_tasks.py',ROOT/'validation/run_phase3.py',ROOT/'validation/run_phase4_curves.py',ROOT/'validation/LMEVAL_PROTOCOL.md']),
         'model_repo':'facebook/opt-125m','model_revision':json.loads((ROOT/'validation/assets_manifest.json').read_text())['model_revision'],
         'versions':{p:importlib.metadata.version(p) for p in ['lm-eval','torch','transformers','datasets','numpy','peft']},
         'device':torch.cuda.get_device_name(0),'development_only':True,'precision':'FP16 model, eager attention; zero few-shot examples; no gradient updates'}
    start=time.perf_counter()
    if a.recipe!='dense':
        meta,moments=load_cache(0);cap=tile_cap(a.rho)
        if a.recipe=='cc_sensitive':
            scores=json.loads((CACHE/'phase3/sensitivity_seed0.json').read_text())['values']
            counts=cc_counts(cap,scores);rec['compression']=compress(model,counts,meta,moments,False)
        else:
            scores=json.loads((CACHE/'phase4/graph_sensitivity_seed0.json').read_text())['values']
            widths=graph_widths(cap,scores);rec['compression']=[slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),widths[i]) for i,b in enumerate(model.model.decoder.layers)]
        del moments
    rec['compression_seconds']=time.perf_counter()-start
    lm=HFLM(pretrained=model,tokenizer=tokenizer,batch_size=4,max_length=2048,device='cuda',add_bos_token=False)
    torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
    result=simple_evaluate(model=lm,tasks=get_tasks(),num_fewshot=0,batch_size=4,limit=None,bootstrap_iters=1000,log_samples=True,
                           random_seed=0,numpy_random_seed=0,torch_random_seed=0,fewshot_random_seed=0)
    rec.update(status='completed',evaluation_seconds=time.perf_counter()-start,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,result=result)
    rec['finished_utc']=datetime.now(timezone.utc).isoformat()
    staged_path=path.with_suffix('.partial.json')
    staged_path.write_text(json.dumps(rec,default=serialize),encoding='utf8')
    staged_path.replace(path)
    print('RESULT',a.recipe,a.rho,json.dumps(result['results']),flush=True)

if __name__=='__main__':main()
