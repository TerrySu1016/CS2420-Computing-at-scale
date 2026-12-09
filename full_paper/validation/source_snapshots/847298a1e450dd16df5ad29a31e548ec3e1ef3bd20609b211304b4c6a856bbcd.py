"""Equal-context structural controls; numerical loop matches the frozen pilot."""
import argparse,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from validation.run_diverse_recovery import build as build_graph,deployment_view
from validation.run_head_recovery import build as build_heads
from validation.run_slice_recovery import build as build_slice
from validation.run_cheap_recovery import frozen_state_digest
from validation.teacher_recovery_ops import disable_dropout
from validation.checkpointed_context_loss import aligned_teacher_kl
from validation.run_opt import CACHE,digest_tensor,evaluate
from validation.prepare_phase3 import digest

LAUNCH=ROOT/'validation/context_memory_probe_launch.json'
LEDGER=ROOT/'validation/results/context_memory_probe.jsonl'

def cpu_copy(value):
    if isinstance(value,torch.Tensor):return value.detach().cpu().clone()
    if isinstance(value,dict):return {k:cpu_copy(v) for k,v in value.items()}
    if isinstance(value,list):return [cpu_copy(v) for v in value]
    if isinstance(value,tuple):return tuple(cpu_copy(v) for v in value)
    return value

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--context',type=int,choices=[512,2048],required=True)
    parser.add_argument('--mode',choices=['graph_fine','graph_kl','graph_heads','slice512'],required=True)
    parser.add_argument('--updates',type=int,choices=[8],required=True)
    args=parser.parse_args();config={'mode':args.mode,'context':args.context,'objective':'kl','updates':args.updates}
    launch=json.loads(LAUNCH.read_text());assert config in launch['plans']
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    old=list(map(json.loads,LEDGER.read_text().splitlines())) if LEDGER.exists() else []
    if any(r['config']==config for r in old):raise RuntimeError('Preserve existing context attempt')
    directory=CACHE/'context_memory_probe'/f'{args.mode}_c{args.context}'
    if directory.exists():raise RuntimeError('Preserve endpoint directory')
    directory.mkdir(parents=True)
    torch.set_num_threads(4);torch.manual_seed(242065)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    data=json.loads((ROOT/'validation/context_recovery_data.json').read_text())
    tokens=torch.load(ROOT/data['token_path'],weights_only=True)
    assert tokens.shape==(2048,2048) and digest_tensor(tokens)==data['token_sha256']
    accumulation=4 if args.context==512 else 2;microbatch=2 if args.context==512 else 1
    record={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),
        'development_only':True,'gradient_recovery':True,'dropout_disabled':True,
        'microbatch':microbatch,'accumulation':accumulation,'training_token_sha256':data['token_sha256'],
        'source_sha256':launch['source_sha256'],'launch_sha256':digest(LAUNCH),
        'input_tokens_per_update':4096,'prediction_positions_per_update':4088}
    hooks=[];wall_start=time.perf_counter()
    try:
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
            torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
        model.config.use_cache=False
        start=time.perf_counter()
        builder=build_heads if args.mode=='graph_heads' else (build_slice if args.mode=='slice512' else build_graph)
        masks,record['build_details'],record['hardware']=builder(model,args.mode,launch)
        record['initialization_seconds']=time.perf_counter()-start
        tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text())
        c4=torch.load(ROOT/hold['token_path'],weights_only=True)
        record['validation_sha256']=digest_tensor(wt);record['development_c4_sha256']=digest_tensor(c4)
        record['before']={'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
        for key,parent_key in [('validation','validation'),('c4_development','development_c4')]:
            assert abs(math.log(record['before'][key]['ppl']/launch['initial_quality'][args.mode][key]['ppl']))<2e-6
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
        frozen=frozen_state_digest(model,set(masks));record['frozen_parameters_sha256']=frozen
        record['mask_sha256']={n:digest_tensor(m) for n,m in masks.items()}
        record['trainable_retained_weights']=sum(int(m.sum()) for m in masks.values())
        optimizer=torch.optim.AdamW(params,lr=1e-5,weight_decay=0.,foreach=False)
        scaler=torch.amp.GradScaler('cuda',init_scale=128.,growth_interval=1000000)
        model.train();model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
        torch.manual_seed(242065);torch.cuda.reset_peak_memory_stats()
        elapsed=0.;interval=time.perf_counter();history=[];endpoints=[]
        for step in range(args.updates):
            optimizer.zero_grad(set_to_none=True);total=0.
            lr=1e-5*min(1.,(step+1)/16)
            for group in optimizer.param_groups:group['lr']=lr
            examples=tokens[step*2:step*2+2].reshape(-1,args.context)
            assert len(examples)==microbatch*accumulation
            for j in range(accumulation):
                batch=examples[j*microbatch:(j+1)*microbatch].cuda()
                with torch.no_grad():target=teacher(batch,use_cache=False).logits
                with torch.autocast('cuda',dtype=torch.float16):
                    logits=model(batch,use_cache=False).logits;loss=aligned_teacher_kl(logits,target)
                if not torch.isfinite(loss):raise FloatingPointError('Nonfinite context objective')
                total+=float(loss.detach());scaler.scale(loss/accumulation).backward()
                del logits,target,loss,batch
            scaler.unscale_(optimizer);norm=torch.nn.utils.clip_grad_norm_(params,1.)
            scale=scaler.get_scale();scaler.step(optimizer);scaler.update()
            if scaler.get_scale()<scale:raise RuntimeError('Skipped update violates equal-target protocol')
            with torch.no_grad():
                for n,mask in masks.items():named[n].mul_(mask)
            if (step+1)%2==0:
                history.append({'updates':step+1,'objective':total/accumulation,'gradient_norm':float(norm),'lr':lr})
                print('CONTEXT RECOVERY',args.context,step+1,total/accumulation,elapsed+time.perf_counter()-interval,flush=True)
            if step+1 in [256,1024]:
                torch.cuda.synchronize();elapsed+=time.perf_counter()-interval
                assert frozen_state_digest(model,set(masks))==frozen
                assert all(torch.all(named[n][~mask]==0) for n,mask in masks.items())
                assert all(p.grad is None for p in teacher.parameters())
                endpoint={'updates':step+1,'input_tokens':(step+1)*4096,'prediction_positions':(step+1)*4088,
                    'training_seconds_including_teacher':elapsed,'peak_allocated_MiB':torch.cuda.max_memory_allocated()/2**20,
                    'mask_preserved':True,'frozen_parameters_unchanged':True,'skipped_updates':0}
                optimizer.zero_grad(set_to_none=True)
                with deployment_view(model,set(masks)):
                    path=directory/f'weights_{step+1}.pt'
                    state={n:t.detach().cpu().clone() for n,t in model.state_dict().items() if n.startswith('model.decoder.layers.')}
                    torch.save({'decoder_state':state,'config':config,'updates':step+1,'launch_sha256':digest(LAUNCH)},path)
                    endpoint.update(endpoint_path=str(path.relative_to(ROOT)),endpoint_sha256=digest(path))
                    endpoint['after']={'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
                    del state
                assert frozen_state_digest(model,set(masks))==frozen
                # Preserve exact continuation state; any extension still needs
                # its own declared budget and equal controls before use.
                state_path=directory/f'training_state_{step+1}.pt';start=time.perf_counter()
                training={'trainable':{n:named[n].detach().cpu().clone() for n in masks},
                    'optimizer':cpu_copy(optimizer.state_dict()),'scaler':scaler.state_dict(),
                    'cpu_rng':torch.get_rng_state(),'cuda_rng':torch.cuda.get_rng_state_all(),
                    'config':config,'updates':step+1,'launch_sha256':digest(LAUNCH),'token_sha256':data['token_sha256']}
                torch.save(training,state_path);del training
                endpoint.update(training_state_path=str(state_path.relative_to(ROOT)),training_state_sha256=digest(state_path),
                    continuation_save_seconds=time.perf_counter()-start)
                endpoints.append(endpoint)
                with LEDGER.open('a',encoding='utf8') as f:f.write(json.dumps({**record,'status':'checkpoint','endpoint':endpoint})+'\n')
                print('CONTEXT CONTROL RESULT',args.mode,args.context,step+1,{k:v['ppl'] for k,v in endpoint['after'].items()},flush=True)
                interval=time.perf_counter()
        record.update(status='completed',endpoints=endpoints,training_history=history,optimizer_updates=args.updates,
            skipped_updates=0,training_seconds_including_teacher=elapsed+time.perf_counter()-interval,wall_seconds=time.perf_counter()-wall_start)
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        for hook in hooks:hook.remove()
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        with LEDGER.open('a',encoding='utf8') as f:f.write(json.dumps(record)+'\n')
    if record['status']!='completed':raise RuntimeError('Context failure retained')
    print('CONTEXT CONTROL COMPLETE',args.mode,args.context,flush=True)

if __name__=='__main__':main()
