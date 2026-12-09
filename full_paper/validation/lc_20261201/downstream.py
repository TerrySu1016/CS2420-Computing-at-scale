"""Secondary full-task, zero-shot evaluation of fixed seed-0 endpoints."""
import argparse,gc,hashlib,importlib.metadata,json,os,random,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
os.environ.setdefault('HF_DATASETS_OFFLINE','1');os.environ.setdefault('HF_HUB_OFFLINE','1')
import numpy as np
import torch
from transformers import AutoTokenizer
from lm_eval import simple_evaluate
from lm_eval.models.huggingface import HFLM
from validation.prepare_lmeval_tasks import get_tasks
from validation.run_lmeval import serialize
from validation.lc_20261201.run import load_model,sha
from ccpack.linear_combination import LCLinear,decode
OUT=ROOT/'validation/results/lc_20261201'
TASKS={'piqa':'acc,none','arc_easy':'acc_norm,none'}

def tasks():
    result=[t for t in get_tasks() if t.config.task in TASKS]
    manifest=json.loads((ROOT/'validation/lmeval_task_manifest.json').read_text())
    assert importlib.metadata.version('lm-eval')==manifest['lm_eval_version']=='0.4.4'
    for t in result:
        docs=t.test_docs() if t.has_test_docs() else t.validation_docs();h=hashlib.sha256()
        for doc in docs:h.update((json.dumps(doc,sort_keys=True,ensure_ascii=False)+'\n').encode('utf-8'))
        expected=next(r for r in manifest['records'] if r['task']==t.config.task)
        assert len(docs)==expected['documents'] and h.hexdigest()==expected['evaluation_document_sha256']
    return result,manifest

@torch.no_grad()
def job(size,method,points):
    path=OUT/'downstream'/f'opt{size}_{method}_g{points}.json';path.parent.mkdir(exist_ok=True)
    if path.exists() and json.loads(path.read_text()).get('status')=='completed':return
    start=time.time();record=dict(status='running',model=size,method=method,points=points,seed=0,rho=.75,
        study_stage='secondary development evaluation',num_fewshot=0,primary_metrics=TASKS,
        source_sha256={str(p.relative_to(ROOT)):sha(p) for p in [Path(__file__),ROOT/'ccpack/linear_combination.py',ROOT/'validation/prepare_lmeval_tasks.py']},
        versions={k:importlib.metadata.version(k) for k in ['torch','transformers','lm-eval','datasets','peft']})
    try:
        tasklist,manifest=tasks();record['task_manifest']=manifest
        model,location=load_model(size)
        if method!='dense':
            name=f'opt{size}_{method}_r0.75_s0_g{points}'
            candidates=[OUT/f'{name}.json',OUT/'cloud350/research'/f'{name}.json']
            source=next(p for p in candidates if p.exists());r=json.loads(source.read_text());assert r['status']=='completed'
            ep=OUT/'endpoints'/f'{name}.pt'
            if not ep.exists():
                assert size=='350m'
                cmd=['C:/Windows/System32/OpenSSH/scp.exe','-i',str(ROOT/'.cache/lc-deploy-20261201/ssh/worker_ed25519'),'-o','BatchMode=yes',
                     f'cclc@136.71.3.211:/opt/cc-research/lc-20261201-opt350/output/research/endpoints/{name}.pt',str(ep)]
                subprocess.run(cmd,check=True,timeout=300)
            assert sha(ep)==r['endpoint_sha256'];record['quality_source']=str(source.relative_to(ROOT));record['endpoint_sha256']=sha(ep)
            for key,e in torch.load(ep,map_location='cuda',weights_only=True).items():
                i,n=key.split('.',1);block=model.model.decoder.layers[int(i)];module=block.get_submodule(n)
                if method=='cc':module.weight.copy_(decode(e).to(module.weight.dtype))
                else:
                    parent,_,leaf=n.rpartition('.');owner=block.get_submodule(parent) if parent else block
                    setattr(owner,leaf,LCLinear(e,module.bias).eval())
        tokenizer=AutoTokenizer.from_pretrained(location,use_fast=False,local_files_only=True)
        lm=HFLM(pretrained=model,tokenizer=tokenizer,batch_size=8,max_length=2048,device='cuda',add_bos_token=False)
        result=simple_evaluate(model=lm,tasks=tasklist,num_fewshot=0,batch_size=8,limit=None,bootstrap_iters=1000,
            log_samples=True,random_seed=0,numpy_random_seed=0,torch_random_seed=0,fewshot_random_seed=0)
        record.update(status='completed',result=result)
        print('TASK RESULT',size,method,points,result['results'],flush=True)
        del lm,model;gc.collect();torch.cuda.empty_cache()
    except Exception as e:record.update(status='failed',error=repr(e),traceback=traceback.format_exc());raise
    finally:
        record['elapsed_seconds']=time.time()-start;path.write_text(json.dumps(record,default=serialize),encoding='utf-8')

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
    if a.prepare_only:
        t,m=tasks();print('PINNED TASKS VERIFIED',[x.config.task for x in t]);return
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);random.seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    # Avoid competing with the local 350M fixed-scale fits.
    deadline=time.monotonic()+7200
    while True:
        state=json.loads((OUT/'local350_fixed_campaign.json').read_text())
        if state['status']=='completed':break
        if state['status']=='failed':raise RuntimeError('Prior local GPU queue failed')
        if time.monotonic()>deadline:raise TimeoutError('Prior local GPU queue did not finish')
        time.sleep(10)
    for size in ('125m','350m'):
        for method,points in [('dense',41),('cc',41),('lc',41),('lc',1)]:job(size,method,points)

if __name__=='__main__':main()
