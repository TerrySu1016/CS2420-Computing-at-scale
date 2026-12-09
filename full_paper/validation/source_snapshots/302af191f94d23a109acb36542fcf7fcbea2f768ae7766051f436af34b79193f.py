"""Fixed-mask end-to-end KL recovery and an explicitly matched CE control."""
import argparse, gc, json, sys, time, traceback
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer, OPTForCausalLM
from validation.run_opt import CACHE, digest_tensor, evaluate
from validation.prepare_phase3 import digest
from validation.run_diverse_recovery import build, deployment_view
from validation.run_cheap_recovery import frozen_state_digest
from validation.teacher_recovery_ops import disable_dropout, teacher_kl

LAUNCH = ROOT/'validation/teacher_recovery_launch.json'
LEDGER = ROOT/'validation/results/teacher_recovery.jsonl'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True)
    parser.add_argument('--objective', choices=['kl','ce'], required=True)
    parser.add_argument('--preflight', action='store_true')
    args = parser.parse_args(); config = {'mode':args.mode,'objective':args.objective}
    launch = json.loads((ROOT/'validation/diverse_recovery_launch.json' if args.preflight else LAUNCH).read_text())
    if args.preflight:
        assert config == {'mode':'cc','objective':'kl'}
    else:
        assert config in launch['plans']
    for path, sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():
        assert digest(ROOT/path) == sha, path
    old = list(map(json.loads,LEDGER.read_text().splitlines())) if LEDGER.exists() else []
    if not args.preflight and any(r['config']==config for r in old):
        raise RuntimeError('Preserve earlier attempt; inspect before rerunning')
    name = args.mode+'_'+args.objective
    directory = CACHE/'teacher_recovery'/name
    if not args.preflight:
        if directory.exists(): raise RuntimeError('Preserve recovery checkpoints')
        directory.mkdir(parents=True)
    torch.set_num_threads(4); torch.manual_seed(242065)
    torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
    data = json.loads((ROOT/'validation/diverse_recovery_data.json').read_text())['groups']['recovery']
    tokens = torch.load(ROOT/data['token_path'],weights_only=True)[:8192]
    record = {'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),
              'development_only':True,'gradient_recovery':True,'dropout_disabled':True,
              'microbatch':2,'accumulation':4,'training_prefix_sha256':digest_tensor(tokens),
              'preflight':args.preflight,'source_sha256':launch['source_sha256'],
              'launch_sha256':digest(ROOT/'validation/diverse_recovery_launch.json' if args.preflight else LAUNCH)}
    hooks = []
    try:
        model = OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
                    torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache = False
        masks,record['build_details'],record['hardware'] = build(model,args.mode,launch)
        if not args.preflight:
            tokenizer = AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
            wt = tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
            hold = json.loads((ROOT/'validation/phase3_holdout.json').read_text())
            c4 = torch.load(ROOT/hold['token_path'],weights_only=True)
            record['validation_sha256'] = digest_tensor(wt); record['development_c4_sha256'] = digest_tensor(c4)
            record['before'] = {'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
        teacher = None
        if args.objective == 'kl':
            teacher = OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
                        torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
            teacher.config.use_cache = False
            for p in teacher.parameters(): p.requires_grad_(False)
        model.float(); disable_dropout(model)
        for p in model.parameters(): p.requires_grad_(False)
        params = dict(model.named_parameters()); trainable = []
        record['mask_sha256'] = {n:digest_tensor(m) for n,m in masks.items()}
        for n,m in masks.items():
            params[n].requires_grad_(True); trainable.append(params[n])
            hooks.append(params[n].register_hook(lambda g,m=m:g*m))
        frozen = frozen_state_digest(model,set(masks)); record['frozen_parameters_sha256'] = frozen
        record['trainable_retained_weights'] = sum(int(m.sum()) for m in masks.values())
        optimizer = torch.optim.AdamW(trainable,lr=1e-5,weight_decay=0,foreach=False)
        scaler = torch.amp.GradScaler('cuda',init_scale=128.,growth_interval=1000000)
        model.train(); model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        torch.manual_seed(242065); torch.cuda.reset_peak_memory_stats()
        elapsed = 0.; interval = time.perf_counter(); history = []; endpoints = []
        total_steps = 8 if args.preflight else 1024
        for step in range(total_steps):
            optimizer.zero_grad(set_to_none=True)
            lr = 1e-5*min(1.,(step+1)/16)
            for group in optimizer.param_groups: group['lr'] = lr
            total = 0.
            for j in range(4):
                batch = tokens[step*8+j*2:step*8+(j+1)*2].cuda()
                if teacher is not None:
                    with torch.no_grad(): target = teacher(batch,use_cache=False).logits[:,:-1]
                with torch.autocast('cuda',dtype=torch.float16):
                    logits = model(batch,use_cache=False).logits[:,:-1]
                    loss = (teacher_kl(logits,target) if teacher is not None else
                            torch.nn.functional.cross_entropy(logits.reshape(-1,logits.shape[-1]).float(),batch[:,1:].reshape(-1)))
                if not torch.isfinite(loss): raise FloatingPointError('Nonfinite recovery objective')
                total += float(loss.detach()); scaler.scale(loss/4).backward()
                del logits,loss,batch
                if teacher is not None: del target
            scaler.unscale_(optimizer); norm = torch.nn.utils.clip_grad_norm_(trainable,1.)
            scale = scaler.get_scale(); scaler.step(optimizer); scaler.update()
            if scaler.get_scale() < scale: raise RuntimeError('Skipped update violates equal-update protocol')
            with torch.no_grad():
                for n,m in masks.items(): params[n].mul_(m)
            if (step+1)%16 == 0:
                history.append({'step':step+1,'objective':total/4,'gradient_norm':float(norm),'lr':lr})
                print('TEACHER RECOVERY',name,step+1,'objective',total/4,
                      'seconds',elapsed+time.perf_counter()-interval,flush=True)
            if step+1 in (256,1024):
                torch.cuda.synchronize(); elapsed += time.perf_counter()-interval
                assert frozen_state_digest(model,set(masks)) == frozen
                assert all(torch.all(params[n][~m]==0) for n,m in masks.items())
                if teacher is not None: assert all(p.grad is None for p in teacher.parameters())
                endpoint = {'updates':step+1,'input_tokens':(step+1)*4096,'prediction_positions':(step+1)*8*511,
                            'training_seconds_including_teacher':elapsed,'skipped_updates':0,
                            'peak_allocated_MiB':torch.cuda.max_memory_allocated()/2**20,
                            'mask_preserved':True,'frozen_parameters_unchanged':True}
                optimizer.zero_grad(set_to_none=True)
                with deployment_view(model,set(masks)):
                    path = directory/f'weights_{step+1}.pt'
                    state = {n:t.detach().cpu().clone() for n,t in model.state_dict().items() if n.startswith('model.decoder.layers.')}
                    torch.save({'decoder_state':state,'config':config,'updates':step+1,'launch_sha256':digest(LAUNCH)},path)
                    endpoint.update(endpoint_path=str(path.relative_to(ROOT)),endpoint_sha256=digest(path))
                    endpoint['after'] = {'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
                    del state
                assert frozen_state_digest(model,set(masks)) == frozen
                endpoints.append(endpoint)
                with LEDGER.open('a',encoding='utf8') as f: f.write(json.dumps({**record,'status':'checkpoint','endpoint':endpoint})+'\n')
                print('TEACHER RESULT',name,step+1,{k:v['ppl'] for k,v in endpoint['after'].items()},flush=True)
                interval = time.perf_counter()
        if args.preflight:
            torch.cuda.synchronize(); elapsed += time.perf_counter()-interval
            assert frozen_state_digest(model,set(masks)) == frozen
            assert all(torch.all(params[n][~m]==0) for n,m in masks.items())
            optimizer.zero_grad(set_to_none=True)
            before = {n:digest_tensor(params[n].detach()) for n in masks}
            with deployment_view(model,set(masks)):
                with torch.no_grad(): model(tokens[:1].cuda(),use_cache=False)
            assert before == {n:digest_tensor(params[n].detach()) for n in masks}
            record.update(peak_allocated_MiB=torch.cuda.max_memory_allocated()/2**20,steps=8,
                          no_quality_evaluation=True,own_source_sha256=digest(Path(__file__)))
        record.update(status='completed',endpoints=endpoints,training_history=history,
                      training_seconds_including_teacher=elapsed,optimizer_updates=total_steps,skipped_updates=0)
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc()); traceback.print_exc()
    finally:
        for hook in hooks: hook.remove()
        record['finished_utc'] = datetime.now(timezone.utc).isoformat()
        if args.preflight:
            path = ROOT/'validation/results/teacher_recovery_preflight.json'
            if path.exists(): raise RuntimeError('Preserve preflight attempt')
            path.write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')
        else:
            with LEDGER.open('a',encoding='utf8') as f: f.write(json.dumps(record)+'\n')
    if record['status']!='completed': raise RuntimeError('Teacher recovery failure retained')
    print('COMPLETE',name,'preflight',args.preflight,'seconds',record['training_seconds_including_teacher'],flush=True)


if __name__=='__main__': main()
