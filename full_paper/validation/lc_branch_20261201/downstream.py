"""Full pinned tasks for the imported default LC, with no additional fitting."""
import gc,importlib.metadata,json,random,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from validation.lc_20261201.downstream import tasks,HFLM,simple_evaluate,serialize,load_model,sha,LCLinear,TASKS
from transformers import AutoTokenizer
import numpy as np
import torch
OUT=ROOT/'validation/results/lc_branch_20261201'


@torch.no_grad()
def job(size):
    dest=OUT/'downstream';dest.mkdir(exist_ok=True);path=dest/f'opt{size}_branch_g41.json'
    if path.exists() and json.loads(path.read_text()).get('status')=='completed':return
    record=dict(status='running',model=size,method='branch',points=41,seed=0,rho=.75,num_fewshot=0,
                primary_metrics=TASKS,study_stage='secondary development evaluation',no_gradient_retraining=True,
                source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in [Path(__file__),
                  ROOT/'validation/lc_20261201/downstream.py',ROOT/'ccpack/linear_combination.py',
                  ROOT/'validation/lc_branch_20261201/TASK_PROTOCOL.md']})
    started=time.time()
    try:
        tasklist,manifest=tasks();record['task_manifest']=manifest
        model,location=load_model(size)
        name=f'opt{size}_branch_r0.75_s0_grid41'
        source=OUT/'small'/(name+'.json');r=json.loads(source.read_text());assert r['status']=='completed'
        endpoint=OUT/'endpoints'/(name+'.pt');assert sha(endpoint)==r['endpoint_sha256']
        record.update(quality_source=source.relative_to(ROOT).as_posix(),endpoint_sha256=sha(endpoint))
        for key,e in torch.load(endpoint,map_location='cuda',weights_only=True).items():
            i,n=key.split('.',1);b=model.model.decoder.layers[int(i)];module=b.get_submodule(n)
            parent,_,leaf=n.rpartition('.');owner=b.get_submodule(parent) if parent else b
            setattr(owner,leaf,LCLinear(e,module.bias).eval())
        tokenizer=AutoTokenizer.from_pretrained(location,use_fast=False,local_files_only=True)
        lm=HFLM(pretrained=model,tokenizer=tokenizer,batch_size=8,max_length=2048,device='cuda',add_bos_token=False)
        result=simple_evaluate(model=lm,tasks=tasklist,num_fewshot=0,batch_size=8,limit=None,bootstrap_iters=1000,
             log_samples=True,random_seed=0,numpy_random_seed=0,torch_random_seed=0,fewshot_random_seed=0)
        record.update(status='completed',result=result)
        print('TASK RESULT',size,result['results'],flush=True)
        del lm,model;gc.collect();torch.cuda.empty_cache()
    except Exception as e:record.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        record['elapsed_seconds']=time.time()-started
        path.write_text(json.dumps(record,default=serialize),encoding='utf-8')


if __name__=='__main__':
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);random.seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    for size in ('125m','350m'):job(size)
