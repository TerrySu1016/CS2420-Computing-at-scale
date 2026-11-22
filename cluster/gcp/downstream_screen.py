"""Full pinned PIQA screen for existing OPT-1.3B endpoints; no additional fitting."""
import argparse
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import time
import traceback
import numpy as np
import torch


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serialize(value):
    if isinstance(value,np.generic): return value.item()
    if isinstance(value,np.ndarray): return value.tolist()
    if isinstance(value,(torch.dtype,torch.device,Path)): return str(value)
    if callable(value): return value.__module__+'.'+value.__name__
    raise TypeError(type(value).__name__)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--parent',required=True)
    parser.add_argument('--assets',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    from transformers import AutoModelForCausalLM,AutoTokenizer
    import lm_eval
    from lm_eval import simple_evaluate
    from lm_eval.api.task import ConfigurableTask
    from lm_eval.models.huggingface import HFLM
    from lm_eval.utils import load_yaml_config
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    parent=Path(args.parent)
    endpoints=json.loads((parent/'result.json').read_text())
    if endpoints['status']!='completed' or endpoints['config']['seed']!=23:
        raise ValueError('Use the completed first replication seed')
    assets=Path(args.assets)
    manifest=json.loads((assets/'manifest.json').read_text())
    for name,digest in manifest['files'].items():
        if sha(assets/name)!=digest: raise RuntimeError('Pinned downstream asset changed')
    if importlib.metadata.version('lm_eval')!='0.4.4':
        raise RuntimeError('Wrong task framework version')
    yaml_path=Path(lm_eval.__file__).parent/'tasks/piqa/piqa.yaml'
    if yaml_path.read_bytes()!=(assets/'piqa.yaml').read_bytes():
        raise RuntimeError('Official task configuration bytes differ')
    config=load_yaml_config(yaml_path=str(yaml_path))
    config.update(dataset_path='json',dataset_name=None,num_fewshot=0,
        dataset_kwargs={'data_files':{split:str(assets/f'{split}.jsonl') for split in ('train','validation','test')},
                        'cache_dir':str(assets/'dataset_cache')})
    task=ConfigurableTask(config=config)
    documents=list(task.validation_docs())
    digest=hashlib.sha256()
    for document in documents:
        digest.update((json.dumps(document,sort_keys=True,ensure_ascii=False)+'\n').encode())
    if len(documents)!=1838 or digest.hexdigest()!=manifest['evaluation_document_sha256']:
        raise RuntimeError('PIQA documents changed')
    torch.set_num_threads(2)
    torch.manual_seed(0);np.random.seed(0);random.seed(0)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    selected=endpoints['model']
    model=AutoModelForCausalLM.from_pretrained(selected['model_id'],revision=selected['revision'],
        local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
    model.requires_grad_(False);model.config.use_cache=False
    tokenizer=AutoTokenizer.from_pretrained(selected['model_id'],revision=selected['revision'],local_files_only=True,use_fast=False)
    record=dict(status='running',model=selected,seed=23,scope='one-seed PIQA screen; not new fitting or independent task confirmation',
        parent_sha256=sha(parent/'result.json'),runner_sha256=sha(__file__),data_manifest_sha256=sha(assets/'manifest.json'),
        document_sha256=digest.hexdigest(),num_fewshot=0,documents=1838,primary_metric='acc,none',
        versions={p:importlib.metadata.version(p) for p in ('lm_eval','torch','transformers','datasets','numpy','peft')},
        shared_gpu=True,hardware_speedup_measured=False,gradient_updates=0,methods={})
    def save():
        tmp=output/'result.tmp'
        tmp.write_text(json.dumps(record,indent=2,default=serialize)+'\n')
        tmp.replace(output/'result.json')
    save()
    try:
        for method in ('dense','nm_ria_lsa_ls','channel_obs_w8_ls','channel_obs_w16_ls'):
            if method!='dense':
                for detail in endpoints['methods'][method]['layers']:
                    file=parent/method/f'layer-{detail["index"]}.pt'
                    if sha(file)!=detail['endpoint_sha256']: raise RuntimeError('Endpoint file changed')
                    fitted=torch.load(file,map_location='cpu')['weight']
                    if fitted.dtype!=torch.float16: raise RuntimeError('Precision changed')
                    if hashlib.sha256(fitted.contiguous().numpy().tobytes()).hexdigest()!=detail['weight_sha256']:
                        raise RuntimeError('Endpoint tensor changed')
                    model.model.decoder.layers[detail['index']].fc2.weight.data.copy_(fitted)
            # Fresh wrapper/request evaluation prevents response-cache reuse across weights.
            lm=HFLM(pretrained=model,tokenizer=tokenizer,batch_size=8,max_length=2048,device='cuda',add_bos_token=False)
            evaluation_task=ConfigurableTask(config=copy.deepcopy(config))
            started=time.monotonic()
            result=simple_evaluate(model=lm,tasks=[evaluation_task],num_fewshot=0,batch_size=8,limit=None,
                bootstrap_iters=1000,log_samples=True,random_seed=0,numpy_random_seed=0,torch_random_seed=0,fewshot_random_seed=0)
            path=output/f'{method}.json'
            path.write_text(json.dumps(result,default=serialize)+'\n')
            record['methods'][method]=dict(status='completed',result_sha256=sha(path),metrics=result['results'],
                seconds=time.monotonic()-started)
            save()
            print('EVALUATED',method,result['results'],flush=True)
            del lm,result,evaluation_task
        record['status']='completed'
    except BaseException as error:
        record.update(status='failed',error=repr(error),traceback=traceback.format_exc())
        traceback.print_exc()
        raise
    finally:
        save()


if __name__=='__main__':
    main()
