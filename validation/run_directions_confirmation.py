"""Evaluate only explicitly frozen finalists on the newly reserved C4 documents.

This runner contains no direction, architecture, budget or checkpoint selection.
The launch file must be created after the complete development comparison and
before the first invocation. Model builders replay its literal choices.
"""
import argparse,gc,json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np
from transformers import OPTForCausalLM
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest
from validation.run_phase3 import load_cache
from validation.run_phase4_curves import slice_ffn
from ccpack.moderate import partial_pairs
from ccpack.dual_ls import row_ls_dual
from ccpack.shared_selection import shared_mask,shared_ls
from ccpack.producer_compaction import compact_ffn
LAUNCH=ROOT/'validation/directions_confirmation_launch.json'
LEDGER=ROOT/'validation/results/directions_confirmation.jsonl'


@torch.no_grad()
def build(plan):
    folder={'opt125':'opt-125m','opt350':'opt-350m','opt13':'opt-1.3b'}[plan['model']]
    model=OPTForCausalLM.from_pretrained(CACHE/folder,local_files_only=True,
        torch_dtype=torch.float16,attn_implementation='eager').eval()
    model.config.use_cache=False
    kind=plan['kind'];details=[]
    if kind=='recovery':
        path=ROOT/plan['endpoint_path'];assert digest(path)==plan['endpoint_sha256']
        checkpoint=torch.load(path,map_location='cpu',weights_only=True)
        state=checkpoint['state_dict']
        # Graph slicing changes only FC1/FC2 dimensions. Recreate those literal
        # checkpoint shapes; loading remains strict for every parameter.
        for i,b in enumerate(model.model.decoder.layers):
            for name in ['fc1','fc2']:
                prefix=f'model.decoder.layers.{i}.{name}'
                w=state[prefix+'.weight'];old=getattr(b,name)
                if w.shape!=old.weight.shape:
                    setattr(b,name,torch.nn.Linear(w.shape[1],w.shape[0],bias=prefix+'.bias' in state,dtype=torch.float16))
        model.load_state_dict(state,strict=True)
        for name,mask in checkpoint['masks'].items():
            assert torch.all(model.get_parameter(name)[~mask]==0),name
        details.append({'endpoint_sha256':plan['endpoint_sha256'],'fixed_mask_verified':True})
        del state,checkpoint
    model.to('cuda')
    if kind in ['dense','recovery']:return model,details
    if kind=='fine_graph':
        meta,moments=load_cache(plan['seed']);assert meta['calibration_sha256']==plan['calibration_sha256']
        for i,b in enumerate(model.model.decoder.layers):
            if plan['allocation'][i]<3072:
                detail=slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),plan['allocation'][i])
                if 'selected_indices_sha256' in plan:
                    assert detail['selected_indices_sha256']==plan['selected_indices_sha256'][str(i)]
                details.append({'block':i,**detail})
        actual=sum((m.weight.shape[0]+127)//128*((m.weight.shape[1]+127)//128)
                   for b in model.model.decoder.layers for m in b.modules() if isinstance(m,torch.nn.Linear))+2358
        assert actual==plan['linear_total_tiles']
        return model,{'layers':details,'linear_total_tiles':actual}
    if kind=='shared':
        from validation.run_direction_a import build as build_shared
        detail,hw,calib=build_shared(model,plan['model'],plan['seed'],plan['rho'],plan['k'],plan['cluster'])
        assert calib==plan['calibration_sha256']
        return model,{'layers':detail,'hardware':hw,'calibration_sha256':calib}
    if kind=='compiled':
        meta,moments=load_cache(plan['seed']);assert meta['calibration_sha256']==plan['calibration_sha256']
        for c,b in zip(plan['choice']['choices'],model.model.decoder.layers):
            i=c['block'];h=moments[f'{i}.fc2'].to('cuda')
            if c['kind']=='graph':
                detail=slice_ffn(b,h,c['width']);assert detail['selected_indices_sha256']==c['selected_indices_sha256']
            elif c['kind']=='cc':
                w=b.fc2.weight.detach();score=w.float().abs()*h.diag().clamp_min(0).sqrt()
                groups,keep,order=shared_mask(score,meta['pairs'][f'{i}.fc2'],c['groups'],c['k'])
                updated,_=shared_ls(w,h,keep,order,c['k'])
                assert digest_tensor(keep)==c['mask_sha256'] and digest_tensor(updated)==c['updated_weight_sha256']
                b.fc2.weight.copy_(updated);detail=compact_ffn(b,groups,keep)
            else:detail={}
            details.append({'id':c['id'],**detail});del h
        return model,details
    if kind=='scale':
        from validation.run_direction_b import DEST,moment,compact_if_needed,work
        meta=json.loads((DEST/'seed0/manifest.json').read_text())
        assert meta['calibration_sha256']==plan['calibration_sha256']
        counts=plan['allocation']
        for i,b in enumerate(model.model.decoder.layers):
            if counts[i]==model.config.ffn_dim:continue
            h=moment(meta,i)
            if plan['recipe']=='graph':detail=slice_ffn(b,h,counts[i])
            else:
                w=b.fc2.weight.detach();score=w.float().abs()*h.diag().clamp_min(0).sqrt()
                groups,keep=partial_pairs(score,meta['layers'][i]['pairs'],counts[i])
                updated,diag=row_ls_dual(w,h,keep,batch_rows=2,return_diagnostics=True)
                assert diag['kept_kkt_relative_residual']<1e-4
                b.fc2.weight.copy_(updated)
                detail={'mask_sha256':digest_tensor(keep),'solver':diag,'compact':compact_if_needed(b,groups,keep)}
                del w,score,keep,updated
            expected=plan.get('layer_support_sha256',{}).get(str(i))
            if expected is not None:
                key='selected_indices_sha256' if plan['recipe']=='graph' else 'mask_sha256'
                assert detail[key]==expected
            details.append({'block':i,**detail});del h;torch.cuda.empty_cache()
            print('Confirmation scale block',i,flush=True)
        hw=work(model,counts if plan['recipe']=='cc' else None)
        assert hw['linear_total_tiles']==plan['linear_total_tiles']
        return model,{'layers':details,'hardware':hw}
    raise ValueError(kind)


def main():
    p=argparse.ArgumentParser();p.add_argument('--id');args=p.parse_args()
    launch=json.loads(LAUNCH.read_text());assert launch['development_screen_complete']
    for name,h in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==h,name
    data=json.loads((ROOT/'validation/directions_data.json').read_text())['groups']['confirmation']
    assert data['token_sha256']==launch['confirmation_token_sha256']
    tokens=torch.load(ROOT/data['token_path'],weights_only=True);assert digest_tensor(tokens)==data['token_sha256']
    torch.set_num_threads(4);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    for plan in launch['plans']:
        if args.id and plan['id']!=args.id:continue
        old=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
        if any(r['id']==plan['id'] and r['status']=='completed' for r in old):continue
        torch.manual_seed(plan.get('seed',0));np.random.seed(plan.get('seed',0));torch.cuda.reset_peak_memory_stats()
        rec={'id':plan['id'],'plan':plan,'started_utc':datetime.now(timezone.utc).isoformat(),
             'launch_sha256':digest(LAUNCH),'confirmation_token_sha256':data['token_sha256'],'source_sha256':launch['source_sha256']}
        model=None;start=time.perf_counter()
        try:
            model,rec['build']=build(plan)
            rec['confirmation']=evaluate(model,tokens.reshape(1,-1),2048)
            rec.update(status='completed',peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
            print('CONFIRMATION',plan['id'],rec['confirmation']['ppl'],flush=True)
        except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
        finally:
            rec.update(finished_utc=datetime.now(timezone.utc).isoformat(),seconds=time.perf_counter()-start)
            with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
            del model;gc.collect();torch.cuda.empty_cache()
        if rec['status']=='failed':raise RuntimeError('Retained confirmation failure; requires review')


if __name__=='__main__':main()
