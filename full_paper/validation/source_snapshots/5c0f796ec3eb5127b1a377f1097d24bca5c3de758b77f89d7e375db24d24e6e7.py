"""Four equal passes over the original 1M-token recovery corpus; development extension."""
import argparse,hashlib,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np,pandas as pd
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.hybrid import decode_choices
from ccpack.moderate import partial_pairs
from ccpack.dual_ls import row_ls_dual
from validation.run_phase3 import load_cache
from validation.run_phase4_curves import slice_ffn
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.run_compaction_followup import hardware
from validation.prepare_phase3 import digest
LAUNCH=ROOT/'validation/direction_c4_launch.json';LEDGER=ROOT/'validation/results/direction_c4.jsonl'

def frozen_state_digest(model,trainable_names):
    h=hashlib.sha256()
    for name,param in model.named_parameters():
        if name not in trainable_names:
            h.update(name.encode());h.update(param.detach().cpu().numpy().tobytes())
    return h.hexdigest()

@torch.no_grad()
def build(model,mode):
    previous=json.loads((ROOT/'validation/compaction_followup_launch.json').read_text())
    plan=next(x for x in previous['plans'] if x['config']=={'model':'opt125','mode':mode,'rho':.75,'seed':0})
    counts,widths=decode_choices(plan['allocation']);meta,moments=load_cache(0)
    masks={};details=[]
    for i,b in enumerate(model.model.decoder.layers):
        for name in ['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']:
            layer=b.get_submodule(name);key=f'{i}.{name}';count=counts[key]
            if count==layer.in_features:continue
            h=moments[key].to('cuda');w=layer.weight.detach()
            score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            groups,keep=partial_pairs(score,meta['pairs'][key],count)
            updated,diag=row_ls_dual(w,h,keep,return_diagnostics=True)
            assert diag['kept_kkt_relative_residual']<1e-4
            layer.weight.copy_(updated);masks[f'model.decoder.layers.{i}.{name}.weight']=keep
            details.append({'key':key,'mask_sha256':digest_tensor(keep),'solver':diag})
        if widths[i]<3072:details.append({'block':i,'graph':slice_ffn(b,moments[f'{i}.fc2'].to('cuda'),widths[i])})
        print('Recovery starting model',mode,i,flush=True)
    for i,b in enumerate(model.model.decoder.layers):
        for name,layer in b.named_modules():
            if isinstance(layer,torch.nn.Linear):
                key=f'model.decoder.layers.{i}.{name}.weight'
                masks.setdefault(key,torch.ones_like(layer.weight,dtype=torch.bool))
    hw=hardware(model,counts,'opt125');assert hw['tiles']==3888
    return masks,details,hw

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['graph','cc','hybrid'],required=True);args=p.parse_args()
    launch=json.loads(LAUNCH.read_text());config=vars(args);assert config in launch['plans']
    for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
    existing=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    if any(r['config']==config and r['status']=='completed' for r in existing):return
    torch.set_num_threads(4);torch.manual_seed(242065);np.random.seed(242065)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    data=json.loads((ROOT/'validation/directions_data.json').read_text())['groups']['recovery']
    tokens=torch.load(ROOT/data['token_path'],weights_only=True);assert digest_tensor(tokens)==data['token_sha256']
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
    rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':launch['source_sha256'],
         'launch_sha256':digest(LAUNCH),'training_token_sha256':data['token_sha256'],'validation_sha256':digest_tensor(wt),
         'heldout_sha256':digest_tensor(c4),'no_gradient_retraining':False,'development_only':True}
    hooks=[]
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
        model.config.use_cache=False;masks,rec['layers'],rec['hardware']=build(model,args.mode)
        rec['before']={'validation':evaluate(model,wt,2048),'c4_heldout':evaluate(model,c4.reshape(1,-1),2048)}
        model.float()
        for parameter in model.parameters():parameter.requires_grad_(False)
        params=dict(model.named_parameters());trainable=[]
        for name,mask in masks.items():
            param=params[name];assert param.shape==mask.shape
            param.requires_grad_(True);trainable.append(param)
            hooks.append(param.register_hook(lambda grad,mask=mask:grad*mask))
        rec['trainable_retained_weights']=sum(int(m.sum()) for m in masks.values())
        frozen=frozen_state_digest(model,set(masks));rec['frozen_parameters_before_sha256']=frozen
        optimizer=torch.optim.AdamW(trainable,lr=1e-5,weight_decay=0,foreach=False)
        scaler=torch.cuda.amp.GradScaler(init_scale=128.,growth_interval=1000000)
        model.train()
        # Non-reentrant checkpoints retain gradients when embeddings are frozen.
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        torch.manual_seed(242065);torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        history=[];updates=0;skipped=0
        for step in range(1024):
            optimizer.zero_grad(set_to_none=True)
            lr=1e-5*min(1.,(step+1)/16)
            for group in optimizer.param_groups:group['lr']=lr
            total=0.
            for j in range(8):
                batch=tokens[(step%256)*8+j][None,:].to('cuda')
                with torch.cuda.amp.autocast(dtype=torch.float16):
                    logits=model(batch,use_cache=False).logits[:,:-1]
                    loss=torch.nn.functional.cross_entropy(logits.reshape(-1,logits.shape[-1]).float(),batch[:,1:].reshape(-1))
                if not torch.isfinite(loss):raise FloatingPointError('Nonfinite training loss')
                total+=float(loss.detach());scaler.scale(loss/8).backward()
                del logits,loss,batch
            scaler.unscale_(optimizer);norm=torch.nn.utils.clip_grad_norm_(trainable,1.)
            oldscale=scaler.get_scale();scaler.step(optimizer);scaler.update()
            skipped+=int(scaler.get_scale()<oldscale);updates+=int(scaler.get_scale()>=oldscale)
            with torch.no_grad():
                for name,mask in masks.items():
                    params[name].mul_(mask)
                    assert torch.all(params[name][~mask]==0),name
            if (step+1)%16==0:
                history.append({'step':step+1,'loss':total/8,'lr':lr,'gradient_norm':float(norm),'skipped_updates':skipped})
                print('RECOVERY4',args.mode,step+1,'loss',total/8,'seconds',time.perf_counter()-start,flush=True)
        if skipped:raise RuntimeError('GradScaler skipped updates; equal-update protocol not satisfied')
        assert updates==1024 and frozen_state_digest(model,set(masks))==frozen
        for hook in hooks:hook.remove()
        hooks=[];model.gradient_checkpointing_disable();model.eval()
        rec.update(training_seconds=time.perf_counter()-start,optimizer_updates=updates,skipped_updates=skipped,
                   input_tokens=4*tokens.numel(),prediction_targets=4*len(tokens)*(tokens.shape[1]-1),
                   unique_input_tokens=tokens.numel(),epochs=4,processed_token_sha256=digest_tensor(tokens.repeat((4,1))),training_history=history,
                   frozen_parameters_unchanged=True,masked_weights_remain_zero=True,
                   training_peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20)
        # The deployment checkpoint is FP16 for all three methods.
        model.half()
        out=CACHE/'directions_recovery4'/args.mode;out.mkdir(parents=True,exist_ok=True)
        path=out/'endpoint.pt';torch.save({'state_dict':model.state_dict(),'config':config,'masks':{n:m.cpu() for n,m in masks.items()}},path)
        rec['endpoint_path']=str(path.relative_to(ROOT));rec['endpoint_sha256']=digest(path)
        rec['after']={'validation':evaluate(model,wt,2048),'c4_heldout':evaluate(model,c4.reshape(1,-1),2048)}
        rec['status']='completed';print('RECOVERY4 RESULT',args.mode,rec['after']['validation']['ppl'],rec['after']['c4_heldout']['ppl'],flush=True)
    except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        for hook in hooks:hook.remove()
        rec['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
    if rec['status']!='completed':raise RuntimeError('Retained failed C attempt')

if __name__=='__main__':main()
