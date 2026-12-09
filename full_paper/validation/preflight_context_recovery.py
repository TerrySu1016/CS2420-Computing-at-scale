"""Eight long-context updates to test resources, with no quality evaluation."""
import json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.run_diverse_recovery import build,deployment_view
from validation.run_cheap_recovery import frozen_state_digest
from validation.teacher_recovery_ops import disable_dropout
from validation.context_recovery_ops import aligned_teacher_kl
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

def main():
    dest=ROOT/'validation/results/context_recovery_preflight.json'
    if dest.exists():raise RuntimeError('Preserve context resource probe')
    files=[Path(__file__),ROOT/'validation/context_recovery_ops.py',ROOT/'tests/test_context_recovery_ops.py',
           ROOT/'validation/CONTEXT_RECOVERY_PROTOCOL.md',ROOT/'validation/teacher_recovery_ops.py']
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot(files),
            'no_quality_evaluation':True,'context':2048,'microbatch':1,'accumulation':2,'input_tokens_per_update':4096,
            'prediction_positions_per_update':4088,'optimizer_placement':'GPU','hooks_removed':False}
    hooks=[]
    try:
        torch.set_num_threads(4);torch.manual_seed(242065)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        launch=json.loads((ROOT/'validation/diverse_recovery_launch.json').read_text())
        for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
        data_path=ROOT/'validation/context_recovery_data.json';data=json.loads(data_path.read_text())
        tokens=torch.load(ROOT/data['token_path'],weights_only=True)
        assert digest_tensor(tokens)==data['token_sha256']
        record['data_manifest_sha256']=digest(data_path);record['training_token_sha256']=data['token_sha256']
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
            torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False
        masks,_,_=build(model,'cc',launch)
        teacher=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
            torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        teacher.config.use_cache=False
        for p in teacher.parameters():p.requires_grad_(False)
        model.float();disable_dropout(model)
        for p in model.parameters():p.requires_grad_(False)
        named=dict(model.named_parameters());params=[]
        for n,mask in masks.items():
            named[n].requires_grad_(True);params.append(named[n])
            hooks.append(named[n].register_hook(lambda g,m=mask:g*m))
        frozen=frozen_state_digest(model,set(masks))
        optimizer=torch.optim.AdamW(params,lr=1e-5,weight_decay=0.,foreach=False)
        scaler=torch.amp.GradScaler('cuda',init_scale=128.,growth_interval=1000000)
        model.train();model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter();history=[]
        for step in range(8):
            optimizer.zero_grad(set_to_none=True);total=0.
            for group in optimizer.param_groups:group['lr']=1e-5*min(1.,(step+1)/16)
            for j in range(2):
                batch=tokens[step*2+j:step*2+j+1].cuda()
                with torch.no_grad():target=teacher(batch,use_cache=False).logits
                with torch.autocast('cuda',dtype=torch.float16):
                    logits=model(batch,use_cache=False).logits;loss=aligned_teacher_kl(logits,target)
                if not torch.isfinite(loss):raise FloatingPointError('Nonfinite probe loss')
                total+=float(loss.detach());scaler.scale(loss/2).backward()
                del logits,loss,target,batch
            scaler.unscale_(optimizer);torch.nn.utils.clip_grad_norm_(params,1.)
            scale=scaler.get_scale();scaler.step(optimizer);scaler.update()
            if scaler.get_scale()<scale:raise RuntimeError('Skipped resource update')
            with torch.no_grad():
                for n,mask in masks.items():named[n].mul_(mask)
            history.append(total/2);print('CONTEXT RESOURCE',step+1,total/2,time.perf_counter()-start,flush=True)
        torch.cuda.synchronize();elapsed=time.perf_counter()-start
        assert frozen_state_digest(model,set(masks))==frozen
        assert all(torch.all(named[n][~mask]==0) for n,mask in masks.items())
        optimizer.zero_grad(set_to_none=True)
        before={n:digest_tensor(named[n].detach()) for n in masks}
        with deployment_view(model,set(masks)):
            with torch.no_grad():model(tokens[:1].cuda(),use_cache=False)
        assert before=={n:digest_tensor(named[n].detach()) for n in masks}
        record.update(status='completed',updates=8,skipped_updates=0,objectives=history,
            elapsed_seconds=elapsed,peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,
            peak_reserved_MiB=torch.cuda.max_memory_reserved()/2**20,mask_preserved=True,
            frozen_parameters_unchanged=True,deployment_view_restored=True)
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        for hook in hooks:hook.remove()
        record['hooks_removed']=True;record['finished_utc']=datetime.now(timezone.utc).isoformat()
        dest.write_text(json.dumps(record,indent=2)+'\n')
    if record['status']!='completed':raise RuntimeError('Context resource failure preserved')
    print('CONTEXT RESOURCE PASSED',record['peak_allocated_MiB'],record['elapsed_seconds'],flush=True)

if __name__=='__main__':main()
