"""Resource-only OPT-350M teacher recovery with CPU Adam state placement."""
import json,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from transformers import OPTForCausalLM
from validation.cpu_offloaded_adam import CPUOffloadedAdamW
from validation.teacher_recovery_ops import disable_dropout,teacher_kl
from validation.run_cheap_recovery import frozen_state_digest
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    path=ROOT/'validation/results/opt350_offload_preflight.json'
    if path.exists():raise RuntimeError('Preserve resource attempt')
    files=[Path(__file__),ROOT/'validation/cpu_offloaded_adam.py',ROOT/'tests/test_cpu_offloaded_adam.py',
           ROOT/'validation/teacher_recovery_ops.py',ROOT/'validation/OPT350_RECOVERY_RESOURCE_PROTOCOL.md']
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot(files),
            'no_quality_evaluation':True,'synthetic_mask_not_a_candidate':True,'microbatch':1,'accumulation':8}
    hooks=[]
    try:
        torch.set_num_threads(4);torch.manual_seed(242118);torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        meta=json.loads((ROOT/'validation/diverse_recovery_data.json').read_text())['groups']['recovery']
        data=torch.load(ROOT/meta['token_path'],weights_only=True)[:64];record['tokens_sha256']=digest_tensor(data)
        teacher=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',local_files_only=True,
                   torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        teacher.config.use_cache=False
        for p in teacher.parameters():p.requires_grad_(False)
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',local_files_only=True,
                   torch_dtype=torch.float16,attn_implementation='eager').eval().cuda().float()
        model.config.use_cache=False;disable_dropout(model)
        for p in model.parameters():p.requires_grad_(False)
        masks={};params=[]
        for name,module in model.named_modules():
            if name.startswith('model.decoder.layers.') and isinstance(module,torch.nn.Linear):
                mask=torch.ones_like(module.weight,dtype=torch.bool);mask[:,::4]=False
                with torch.no_grad():module.weight.mul_(mask)
                masks[name+'.weight']=mask;module.weight.requires_grad_(True);params.append(module.weight)
                hooks.append(module.weight.register_hook(lambda g,m=mask:g*m))
        frozen=frozen_state_digest(model,set(masks));named=dict(model.named_parameters())
        optimizer=CPUOffloadedAdamW(params,lr=1e-5,weight_decay=0.)
        scaler=torch.amp.GradScaler('cuda',init_scale=128.,growth_interval=1000000)
        model.train();model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        torch.cuda.reset_peak_memory_stats();start=time.perf_counter();history=[]
        for step in range(8):
            optimizer.zero_grad(set_to_none=True);total=0.
            for j in range(8):
                batch=data[step*8+j:step*8+j+1].cuda()
                with torch.no_grad():target=teacher(batch,use_cache=False).logits[:,:-1]
                with torch.autocast('cuda',dtype=torch.float16):
                    output=model(batch,use_cache=False).logits[:,:-1];loss=teacher_kl(output,target)
                assert torch.isfinite(loss)
                total+=float(loss.detach());scaler.scale(loss/8).backward();del batch,target,output,loss
            scaler.unscale_(optimizer);torch.nn.utils.clip_grad_norm_(params,1.)
            scale=scaler.get_scale();scaler.step(optimizer);scaler.update();assert scaler.get_scale()>=scale
            with torch.no_grad():
                for name,mask in masks.items():named[name].mul_(mask)
            history.append(total/8);print('OFFLOAD RESOURCE',step+1,total/8,time.perf_counter()-start,flush=True)
        torch.cuda.synchronize()
        assert frozen_state_digest(model,set(masks))==frozen
        assert all(torch.all(named[name][~mask]==0) for name,mask in masks.items())
        assert all(p.grad is None for p in teacher.parameters())
        record.update(status='completed',updates=8,skipped_updates=0,objectives=history,
                      elapsed_seconds_including_offload=time.perf_counter()-start,
                      peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,
                      peak_reserved_MiB=torch.cuda.max_memory_reserved()/2**20,
                      frozen_parameters_unchanged=True,mask_preserved=True,
                      source_model_config_sha256=digest(CACHE/'opt-350m/config.json'))
    except Exception as exc:record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        for hook in hooks:hook.remove()
        record['finished_utc']=datetime.now(timezone.utc).isoformat();path.write_text(json.dumps(record,indent=2)+'\n')
    if record['status']!='completed':raise RuntimeError('Resource failure retained')
    print('OPT350 RESOURCE PASSED',record['peak_allocated_MiB'],record['elapsed_seconds_including_offload'])


if __name__=='__main__':main()
