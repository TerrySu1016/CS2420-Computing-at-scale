"""Full pinned downstream tasks with an explicit packed-or-decoder endpoint format."""
import argparse,hashlib,importlib.metadata,json,random,re,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from lm_eval import simple_evaluate
from lm_eval.models.huggingface import HFLM
from validation.prepare_lmeval_tasks import get_tasks
from validation.recovery_endpoints import restore_decoder_state
from validation.packed_endpoints import restore_packed_linears
from validation.prepare_phase3 import digest
from validation.run_lmeval import serialize


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--launch',required=True)
    parser.add_argument('--name',required=True)
    args=parser.parse_args();assert re.fullmatch('[a-z0-9_]+',args.name)
    launchpath=ROOT/args.launch;launch=json.loads(launchpath.read_text())
    assert launch['status']=='frozen' and launch['num_fewshot']==0
    assert launch['primary_metrics']=={'piqa':'acc,none','hellaswag':'acc_norm,none','arc_easy':'acc_norm,none'}
    assert any((ROOT/p).resolve()==Path(__file__).resolve() and sha==digest(Path(__file__))
        for p,sha in launch['source_sha256'].items())
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    manifestpath=ROOT/'validation/lmeval_task_manifest.json'
    assert digest(manifestpath)==launch['task_manifest_sha256']
    manifest=json.loads(manifestpath.read_text())
    assert importlib.metadata.version('lm-eval')==manifest['lm_eval_version']=='0.4.4'
    plan=next(p for p in launch['plans'] if p['name']==args.name)
    assert plan['model_folder'] in ['opt-125m','opt-350m']
    out=ROOT/'validation/results/main_endpoint_tasks';out.mkdir(exist_ok=True)
    destination=out/f'{args.name}.json'
    if destination.exists():raise RuntimeError('Preserve downstream endpoint result')
    rec={'started_utc':datetime.now(timezone.utc).isoformat(),'plan':plan,'launch_sha256':digest(launchpath),
        'task_manifest_sha256':digest(manifestpath),'source_sha256':launch['source_sha256'],
        'study_stage':launch['study_stage'],'primary_metrics':launch['primary_metrics'],
        'versions':{p:importlib.metadata.version(p) for p in ['lm-eval','torch','transformers','datasets','numpy','peft']}}
    try:
        torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0);random.seed(0)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        folder=ROOT/'.cache/proposalc'/plan['model_folder']
        assert digest(folder/'pytorch_model.bin')==plan['base_weight_sha256']
        model=OPTForCausalLM.from_pretrained(folder,local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval()
        if plan['topology']=='slice':
            from validation.slice_endpoints import restore_slice_state
            initial=plan['slice_initializer'];p=ROOT/initial['path'];assert digest(p)==initial['sha256']
            state=torch.load(p,map_location='cpu',weights_only=True)
            restore_slice_state(model,state['state_dict'],initial['dimension']);del state
        else:assert plan['topology']=='standard'
        if plan.get('endpoint_format')=='packed_linears':
            assert plan['topology']=='standard'
            path=ROOT/plan['endpoint_path'];assert digest(path)==plan['endpoint_sha256']
            state=torch.load(path,map_location='cpu',weights_only=True)
            rec['packed_deployment_audit']=restore_packed_linears(model,state)
            del state
        else:
            assert plan.get('endpoint_format') in [None,'decoder_state']
            if plan.get('endpoint_path'):
                path=ROOT/plan['endpoint_path'];assert digest(path)==plan['endpoint_sha256']
                state=torch.load(path,map_location='cpu',weights_only=True)['decoder_state']
                if plan['topology']=='slice':
                    incompatible=model.load_state_dict(state,strict=False)
                    assert not incompatible.unexpected_keys
                    assert all(not n.startswith('model.decoder.layers.') for n in incompatible.missing_keys)
                else:rec['restored_topology']=restore_decoder_state(model,state)
                if plan.get('support_parent'):
                    support=plan['support_parent'];p=ROOT/support['path'];assert digest(p)==support['sha256']
                    masks=torch.load(p,map_location='cpu',weights_only=True)
                    for key,item in masks.items():
                        if isinstance(item,dict) and 'keep' in item:
                            w=state[f'model.decoder.layers.{key}.weight']
                            assert w.shape==item['keep'].shape and torch.all(w[~item['keep']]==0)
                    rec['packed_support_preserved']=True;del masks
                del state
        model.cuda().eval();model.config.use_cache=False
        tokenizer=AutoTokenizer.from_pretrained(folder,local_files_only=True,use_fast=False)
        tasks=get_tasks();rec['task_document_hashes']={}
        for task in tasks:
            docs=task.test_docs() if task.has_test_docs() else task.validation_docs()
            h=hashlib.sha256()
            for doc in docs:h.update((json.dumps(doc,sort_keys=True,ensure_ascii=False)+'\n').encode('utf8'))
            expected=next(r for r in manifest['records'] if r['task']==task.config.task)
            assert h.hexdigest()==expected['evaluation_document_sha256'] and len(docs)==expected['documents']
            rec['task_document_hashes'][task.config.task]=h.hexdigest()
        lm=HFLM(pretrained=model,tokenizer=tokenizer,batch_size=4,max_length=2048,device='cuda',add_bos_token=False)
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        result=simple_evaluate(model=lm,tasks=tasks,num_fewshot=0,batch_size=4,limit=None,
            bootstrap_iters=1000,log_samples=True,random_seed=0,numpy_random_seed=0,torch_random_seed=0,fewshot_random_seed=0)
        rec.update(status='completed',result=result,evaluation_seconds=time.perf_counter()-start,
            peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        print('RECOVERED TASK RESULTS',args.name,result['results'],flush=True)
    except Exception as exc:
        rec.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    rec['finished_utc']=datetime.now(timezone.utc).isoformat()
    destination.write_text(json.dumps(rec,default=serialize),encoding='utf8')
    if rec['status']!='completed':raise RuntimeError('Downstream failure preserved')

if __name__=='__main__':main()
