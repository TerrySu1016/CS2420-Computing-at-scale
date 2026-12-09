"""Author-style add_batch continuation; never overwrite the original campaign."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import signal
import sys
import time
import traceback


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--source',required=True)
    parser.add_argument('--data-dir',required=True)
    parser.add_argument('--parents',nargs=2,required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    source=Path(args.source)
    sys.path.insert(0,str(source))
    sys.path.insert(0,str(source/'validation/vendor/sparsegpt'))
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from ccpack.sparsegpt_mask_audit import audited_sparsegpt_class
    from cluster.gcp.collision_scale import initial_hidden,NAMES,dump,verify_source
    from validation.cluster_scale.pilot import evaluate,tokens_for_run,tensor_digest
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    record={'status':'running','started_utc':datetime.now(timezone.utc).isoformat(),
        'source_manifest_sha256':verify_source(),'runner_sha256':sha(__file__),
        'gpu':torch.cuda.get_device_name(),'gradient_updates':0,'records':[],
        'scope':'Corrected SparseGPT only; author add_batch sequence normalization; existing candidates unchanged'}
    dest=output/'result.json'
    dump(dest,record)
    start=time.perf_counter()
    def terminate(signum,frame):
        raise TimeoutError(f'Received signal {signum}')
    signal.signal(signal.SIGTERM,terminate)
    try:
        torch.set_num_threads(4)
        torch.manual_seed(11)
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        catalog=json.loads((source/'validation/cluster_scale/model_catalog.json').read_text())
        with torch.no_grad():
            for index,parent_path in enumerate(args.parents):
                parent=json.loads(Path(parent_path).read_text())
                assert parent['methods']['dense']['status']=='completed'
                entry=catalog[index]
                assert parent['model']==entry and parent['source_manifest_sha256']==record['source_manifest_sha256']
                tokenizer=AutoTokenizer.from_pretrained(entry['model_id'],revision=entry['revision'],use_fast=True,local_files_only=True)
                calibration,evaluations,identity=tokens_for_run(tokenizer,args.data_dir,11,128,2048)
                evaluations={k:v[:32] for k,v in evaluations.items()}
                assert identity['calibration_token_sha256']==parent['data']['calibration_token_sha256']
                assert {k:tensor_digest(v) for k,v in evaluations.items()}==parent['data']['used_evaluation_token_sha256']
                model=AutoModelForCausalLM.from_pretrained(entry['model_id'],revision=entry['revision'],
                    torch_dtype=torch.float16,attn_implementation='eager',local_files_only=True).eval().cuda()
                model.config.use_cache=False
                for parameter in model.parameters():parameter.requires_grad_(False)
                current={'status':'running','model':entry,'parent_record_sha256':sha(parent_path),'data':parent['data'],
                    'dense_reused_without_evaluation':parent['methods']['dense']['evaluation'],
                    'layers':[],'evaluation':{}}
                record['records'].append(current)
                hidden,kwargs=initial_hidden(model,calibration)
                for block_index,block in enumerate(model.model.decoder.layers):
                    solvers={n:audited_sparsegpt_class()(block.get_submodule(n)) for n in NAMES}
                    handles=[]
                    def collect(solver):
                        def hook(module,inp,out):
                            solver.add_batch(inp[0].detach(),out.detach())
                        return hook
                    try:
                        for name,solver in solvers.items():
                            handles.append(block.get_submodule(name).register_forward_hook(collect(solver)))
                        for value in hidden:block(value.cuda(),**kwargs)
                    finally:
                        for handle in handles:handle.remove()
                    for name,solver in solvers.items():
                        moment=solver.H
                        dead=torch.diag(moment)==0
                        diagonal=moment.diag()
                        detail={'block':block_index,'name':name,'nsamples':solver.nsamples,
                            'dead_input_columns':int(dead.sum()),'calibration_h_sha256':tensor_digest(moment),
                            'mean_original_diagonal':float(diagonal.mean()),
                            'actual_damping':float(.01*torch.where(dead,torch.ones_like(diagonal),diagonal).mean())}
                        assert solver.nsamples==128
                        solver.fasterprune(.5,prunen=2,prunem=4,blocksize=128,percdamp=.01)
                        weights=block.get_submodule(name).weight.detach()
                        keep=solver.recorded_keep
                        assert torch.all(keep.reshape(len(weights),-1,4).sum(-1)==2)
                        path=output/f'm{index}-block{block_index}-{name}.pt'
                        torch.save({'weight':weights.cpu(),'keep':keep.cpu()},path)
                        detail.update(endpoint=path.name,endpoint_sha256=sha(path))
                        current['layers'].append(detail)
                        solver.free()
                    del solvers,moment,weights,keep,solver
                    hidden=[block(value.cuda(),**kwargs)[0].detach().cpu() for value in hidden]
                    dump(dest,record)
                    print('BLOCK',index,block_index,flush=True)
                for dataset,windows in evaluations.items():
                    current['evaluation'][dataset]=evaluate(model,windows)
                    print('EVAL',index,dataset,current['evaluation'][dataset]['ppl'],flush=True)
                    dump(dest,record)
                current['status']='completed'
                del model,hidden,kwargs
                torch.cuda.empty_cache()
                dump(dest,record)
        record['status']='completed'
    except BaseException:
        record.update(status='failed',error=traceback.format_exc())
        raise
    finally:
        record.update(seconds=time.perf_counter()-start,finished_utc=datetime.now(timezone.utc).isoformat())
        dump(dest,record)


if __name__=='__main__':main()
