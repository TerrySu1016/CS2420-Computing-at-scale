"""Equal-budget CC comparison: score-then-LS versus LS-aware survivor search."""
import argparse,gc,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd,torch
from transformers import AutoTokenizer,OPTForCausalLM
from ccpack.moderate import partial_pairs,work_record
from ccpack.dual_ls import row_ls_dual
from ccpack.ls_selection import select_with_ls
from ccpack.core import pack
from validation.run_phase3 import load_cache
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest
LAUNCH=ROOT/'validation/ls_selection_launch.json'
LEDGER=ROOT/'validation/results/ls_selection.jsonl'


@torch.no_grad()
def build(model,config,launch):
    meta,moments=load_cache(config['seed'])
    counts=launch['allocations'][f"{config['seed']}:{config['rho']}"]
    layers=[];saved={};checked=False
    for key,count in counts.items():
        i,name=key.split('.',1);layer=model.model.decoder.layers[int(i)].get_submodule(name)
        if count==layer.in_features:continue
        w=layer.weight.detach().clone();h=moments[key].to('cuda')
        score=w.float().abs()*h.diag().clamp_min(0).sqrt()
        groups,initial=partial_pairs(score,meta['pairs'][key],count)
        start=time.perf_counter();audit=None
        if config['method']=='select_ls':
            keep,audit=select_with_ls(w,h,groups,initial,**launch['search'])
        else:keep=initial
        updated,diag=row_ls_dual(w,h,keep,eta=.01,return_diagnostics=True)
        assert diag['kept_kkt_relative_residual']<1e-4
        delta=updated.float()-w.float();error=float(((delta@h)*delta).sum())
        energy=float(((w.float()@h)*w.float()).sum())
        anchored=error+float(.01*h.diag().mean()*delta.square().sum())
        if not checked:
            packed,_=pack(updated.float().cpu().numpy(),groups,allowed=keep.cpu().numpy())
            probe=np.random.default_rng(242072).normal(size=(w.shape[1],4)).astype('float32')
            np.testing.assert_allclose(packed.matmul(probe),updated.float().cpu().numpy()@probe,rtol=3e-4,atol=3e-5)
            checked=True
        layer.weight.copy_(updated)
        record={'key':key,'shape':list(w.shape),'retained_per_row':count,'groups':groups,
            'initial_mask_sha256':digest_tensor(initial),'mask_sha256':digest_tensor(keep),
            'weight_sha256':digest_tensor(updated),'solver':diag,'search':audit,
            'calibration_reconstruction':error,'calibration_energy':energy,'calibration_nmse':error/energy,
            'anchored_objective_fp16':anchored,'seconds':time.perf_counter()-start}
        layers.append(record);saved[key]={'weights':updated.cpu(),'keep':keep.cpu(),'groups':groups}
        print('LAYER',config,key,'NMSE',error/energy,'changed',audit['changed_choices'] if audit else 0,
              'seconds',record['seconds'],flush=True)
        del w,h,score,updated,delta,initial,keep
    hw=work_record(counts,'cc')
    hw['producer_compaction']=False
    hw['deployment_changes']='Same groups, selector count, weight slots and tile work; only static selector bits and weight values change.'
    output=CACHE/'ls_selection'/f"{config['method']}_rho{config['rho']}_seed{config['seed']}.pt"
    torch.save(saved,output)
    return layers,hw,meta['calibration_sha256'],output


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--method',choices=['score_ls','select_ls'],required=True)
    parser.add_argument('--rho',type=float,required=True);parser.add_argument('--seed',type=int,required=True)
    config=vars(parser.parse_args());launch=json.loads(LAUNCH.read_text());assert config in launch['plans']
    for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
    old=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in old):return
    torch.set_num_threads(4);torch.manual_seed(config['seed']);np.random.seed(config['seed'])
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    held=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
    c4=torch.load(ROOT/held['token_path'],weights_only=True);assert digest_tensor(c4)==held['token_sha256']
    fresh=torch.load(ROOT/launch['confirmation']['token_path'],weights_only=True)
    assert digest_tensor(fresh)==launch['confirmation']['token_sha256']
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'launch_sha256':digest(LAUNCH),
         'source_sha256':launch['source_sha256'],'no_gradient_retraining':True,
         'validation_sha256':digest_tensor(wt),'development_c4_sha256':digest_tensor(c4),
         'confirmation_sha256':digest_tensor(fresh)}
    start=time.perf_counter()
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;torch.cuda.reset_peak_memory_stats();compression=time.perf_counter()
        rec['layers'],rec['hardware'],rec['calibration_sha256'],endpoint=build(model,config,launch)
        rec['compression_seconds']=time.perf_counter()-compression
        rec.update(endpoint_path=str(endpoint.relative_to(ROOT)),endpoint_sha256=digest(endpoint))
        rec['validation']=evaluate(model,wt,2048)
        rec['development_c4']=evaluate(model,c4.reshape(1,-1),2048)
        rec['confirmation']=evaluate(model,fresh.reshape(1,-1),2048)
        rec['peak_MiB']=torch.cuda.max_memory_allocated()/2**20
        rec['status']='completed'
        print('RESULT',config,rec['validation']['ppl'],rec['development_c4']['ppl'],rec['confirmation']['ppl'],flush=True)
    except Exception as error:
        rec.update(status='failed',error=repr(error),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        rec.update(finished_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start)
        with LEDGER.open('a') as file:file.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Failed attempt retained in ledger')


if __name__=='__main__':main()
