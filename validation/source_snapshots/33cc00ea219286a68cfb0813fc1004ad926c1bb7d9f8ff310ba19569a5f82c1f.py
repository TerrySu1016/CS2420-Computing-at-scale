"""Frozen batch-OBS finalist transfer on three existing OPT-125M development seeds."""
import argparse,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.conditional_packing import conditional_packing
from ccpack.dual_ls import row_ls_dual
from validation.run_phase3 import load_cache
from ccpack.moderate import partial_pairs
from ccpack.core import pack
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


@torch.no_grad()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,choices=[0,1,2],required=True)
    args=parser.parse_args();config={'seed':args.seed,'rho':.82,'method':'obs_parallel'}
    launch_path=ROOT/'validation/opt125_moderate_batch_v2_launch.json'
    launch=json.loads(launch_path.read_text());assert config in launch['plans']
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    ledger=ROOT/'validation/results/opt125_moderate_batch.jsonl'
    if ledger.exists() and any(r['config']==config for r in map(json.loads,ledger.read_text().splitlines())):
        raise RuntimeError('Preserve previous transfer attempt')
    sources=['validation/run_opt125_moderate_batch_v2.py','validation/OPT125_MODERATE_PROVENANCE_EXTENSION.md','validation/OPT125_MODERATE_BATCH_PROTOCOL.md',
        'ccpack/conditional_packing.py','ccpack/cheap_selection.py','ccpack/dual_ls.py','ccpack/moderate.py','ccpack/core.py',
        'validation/run_opt.py','validation/run_phase3.py']
    record={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot([ROOT/p for p in sources]),
        'development_only':True,'gradient_recovery':False,'novel_algorithm_claimed':False,'layers':[],
        'launch_sha256':digest(launch_path)}
    try:
        torch.set_num_threads(4);torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        parent_path=ROOT/'validation/results/phase4_refined.jsonl'
        parent=next(r for r in map(json.loads,parent_path.read_text().splitlines()) if r['status']=='completed'
            and r['config']=={'recipe':'cc_sensitive','rho':.82,'seed':args.seed,'tile_cap':4248})
        record['parent_source_checks']=[]
        for p,sha in parent['code_sha256'].items():
            current=digest(ROOT/p)
            if Path(p).name=='PHASE4_PLAN.md':
                archive=ROOT/'validation/source_snapshots'/(sha+'.md')
                assert digest(archive)==sha
                record['parent_source_checks'].append({'path':p,'historical_sha256':sha,
                    'current_sha256':current,'archive_path':str(archive.relative_to(ROOT))})
            else:assert current==sha,p
        meta_path=CACHE/f'phase3/cache_seed{args.seed}.json';meta,all_moments=load_cache(args.seed)
        assert meta['moment_sha256']==parent['moment_sha256']
        assert meta['status']=='completed' and meta['calibration_sha256']==parent['calibration_sha256']
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
            torch_dtype=torch.float16,attn_implementation='eager').eval().cuda();model.config.use_cache=False
        expected={r['key']:r for r in parent['layers'] if r['compressed']};saved={};start=time.perf_counter()
        record.update(parent_ledger_sha256=digest(parent_path),parent_config=parent['config'],
            parent_quality={'validation':parent['validation'],'c4_development':parent['c4_heldout']},
            calibration_manifest_sha256=digest(meta_path),calibration_sha256=meta['calibration_sha256'],
            dense_model_sha256=digest(CACHE/'opt-125m/pytorch_model.bin'),allocation=parent['allocation'],
            hardware=parent['hardware'],parent_initial_mask_checks=[])
        for i,block in enumerate(model.model.decoder.layers):
            moments={key.split('.',1)[1]:h for key,h in all_moments.items() if key.startswith(str(i)+'.')}
            for name,module in block.named_modules():
                if not isinstance(module,torch.nn.Linear):continue
                key=f'{i}.{name}';count=parent['allocation'][key]
                if count==module.in_features:continue
                w=module.weight.detach();h=moments[name].cuda()
                groups,initial=partial_pairs(w.float().abs()*h.diag().clamp_min(0).sqrt(),meta['pairs'][key],count)
                assert digest_tensor(initial)==expected[key]['mask_sha256'],key
                record['parent_initial_mask_checks'].append({'key':key,'mask_sha256':expected[key]['mask_sha256']})
                torch.cuda.synchronize();begin=time.perf_counter()
                updated,mask,batch_groups,batch_initial,solver=conditional_packing(
                    w,h,meta['pairs'][key],count,'obs_parallel')
                assert batch_groups==groups and torch.equal(batch_initial,initial)
                assert solver['fits']==2 and solver['anchored_after']<=solver['anchored_before']*(1+1e-7)
                assert torch.isfinite(updated).all()
                del batch_initial
                assert torch.all(mask.sum(1)==count) and torch.all(updated[~mask]==0)
                torch.cuda.synchronize();seconds=time.perf_counter()-begin
                if not saved:
                    import numpy as np
                    packed,_=pack(updated.float().cpu().numpy(),groups,allowed=mask.cpu().numpy())
                    x=np.random.default_rng(242135).normal(size=(w.shape[1],3)).astype('float32')
                    np.testing.assert_allclose(packed.matmul(x),updated.float().cpu().numpy()@x,rtol=4e-4,atol=8e-5)
                module.weight.copy_(updated)
                saved[key]={'weights':updated.cpu(),'keep':mask.cpu(),'groups':groups,'rotated':None}
                record['layers'].append({'key':key,'seconds':seconds,'solver':solver,
                    'changed_survivors':int((mask!=initial).sum())//2,'mask_sha256':digest_tensor(mask),
                    'weight_sha256':digest_tensor(updated),'retained_per_row':count})
                print('OPT125 MODERATE BATCH',args.seed,key,seconds,flush=True)
                del h,mask,updated,initial
            del moments
        record['compression_seconds']=time.perf_counter()-start
        assert len(saved)==len(expected) and len(saved)>=12
        directory=CACHE/'opt125_moderate_selection';directory.mkdir(exist_ok=True)
        endpoint=directory/f'obs_parallel_rho0.82_seed{args.seed}.pt'
        if endpoint.exists():raise RuntimeError('Preserve OBS transfer endpoint')
        torch.save(saved,endpoint);record.update(endpoint_path=str(endpoint.relative_to(ROOT)),endpoint_sha256=digest(endpoint))
        tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
        assert digest_tensor(wt)==parent['validation_sha256'] and digest_tensor(c4)==parent['heldout_sha256']
        record.update(validation_sha256=digest_tensor(wt),development_c4_sha256=digest_tensor(c4),
            validation=evaluate(model,wt,2048),c4_development=evaluate(model,c4.reshape(1,-1),2048),status='completed')
        print('OPT125 MODERATE BATCH RESULT',args.seed,record['validation']['ppl'],record['c4_development']['ppl'],flush=True)
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        with ledger.open('a',encoding='utf8') as f:f.write(json.dumps(record)+'\n')
    if record['status']!='completed':raise RuntimeError('Transfer failure retained')


if __name__=='__main__':main()
