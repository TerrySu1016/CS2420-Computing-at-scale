"""Complete head/FFN structural frontier on the second OPT checkpoint."""
import argparse,copy,gc,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pandas as pd
import torch
from transformers import OPTForCausalLM,AutoTokenizer
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.run_opt350 import tile_cap
from validation.run_head_ffn_baseline import head_option,choose
from validation.run_phase4_curves import slice_ffn
from validation.run_phase3 import mean_kl
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

WIDTHS=list(range(4096,2047,-128))
RATIOS=[.90,.925,.935,.95]


def load_model():
    m=OPTForCausalLM.from_pretrained(CACHE/'opt-350m',local_files_only=True,
        torch_dtype=torch.float16,attn_implementation='eager').eval().cuda()
    m.config.use_cache=False;assert m.config.do_layer_norm_before is False
    return m


@torch.no_grad()
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,choices=[0,1,2],required=True)
    args=parser.parse_args();launchpath=ROOT/'validation/opt350_head_ffn_launch.json';launch=json.loads(launchpath.read_text())
    for p,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/p)==sha,p
    out=ROOT/f'validation/results/opt350_head_ffn_seed{args.seed}.json'
    if out.exists():raise RuntimeError('Preserve second-model head frontier attempt')
    record={'seed':args.seed,'started_utc':datetime.now(timezone.utc).isoformat(),'launch_sha256':digest(launchpath),
        'source_sha256':launch['source_sha256'],'development_only':True,'gradient_recovery':False,'points':[]}
    try:
        torch.set_num_threads(4);torch.manual_seed(args.seed)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        meta_path=CACHE/f'phase4_opt350/seed{args.seed}/manifest.json';meta=json.loads(meta_path.read_text())
        assert meta['status']=='completed'
        tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-350m',local_files_only=True,use_fast=False)
        _,calibration,info=prepare_tokens(tokenizer,args.seed,128,2048)
        assert info['token_sha256']==meta['calibration_sha256']
        inputs=calibration[:4];record.update(calibration_sha256=info['token_sha256'],scoring_token_sha256=digest_tensor(inputs))
        model=load_model();teacher=[model(ids[None,:].cuda(),use_cache=False).logits[0,:-1].cpu() for ids in inputs]
        lists=[];tables=[];start=time.perf_counter()
        for i,block in enumerate(model.model.decoder.layers):
            info=meta['layers'][i];path=ROOT/info['moment_path'];assert digest(path)==info['moment_sha256']
            moments=torch.load(path,map_location='cpu',weights_only=True)['h']
            h=moments['fc2'].cuda();ffn=[{'width':4096,'proxy':0.}]
            original_up,original_down=block.fc1,block.fc2
            for width in WIDTHS[1:]:
                try:
                    details=slice_ffn(block,h,width);score=max(0.,mean_kl(model,teacher,inputs))
                    ffn.append({'width':width,'proxy':score,'compaction':details})
                finally:block.fc1,block.fc2=original_up,original_down
            del h
            h=moments['self_attn.out_proj'].cuda()
            importance=(block.self_attn.out_proj.weight.float().square()*h.diag()[None,:]).reshape(1024,16,64).sum((0,2))
            order=torch.argsort(importance,stable=True).cpu().tolist()
            heads=[{'heads':list(range(16)),'proxy':0.}];original_attention=block.self_attn
            for removed in [2,4,8]:
                kept=sorted(set(range(16))-set(order[:removed]))
                try:
                    block.self_attn=copy.deepcopy(original_attention);solver=head_option(block,h,kept)
                    heads.append({'heads':kept,'proxy':max(0.,mean_kl(model,teacher,inputs)),'solver':solver})
                finally:block.self_attn=original_attention
            alternatives=[{'block':i,'width':f['width'],'heads':a['heads'],
                'decoder_tiles':16*len(a['heads'])+16*(f['width']//128),
                'proxy':f['proxy']+a['proxy'],'ffn_proxy':f['proxy'],'head_proxy':a['proxy']}
                for f in ffn for a in heads]
            lists.append(alternatives);tables.append({'block':i,'ffn':ffn,'heads':heads})
            del h,moments
            print('OPT350 HEAD CANDIDATES',args.seed,i,len(alternatives),time.perf_counter()-start,flush=True)
        record.update(candidate_tables=tables,candidate_lists=lists,candidate_seconds=time.perf_counter()-start)
        table_path=CACHE/f'opt350_head_ffn/candidates_seed{args.seed}.json'
        if table_path.exists():raise RuntimeError('Preserve candidate table')
        table_path.write_text(json.dumps(record,indent=2)+'\n')
        record.update(candidate_path=str(table_path.relative_to(ROOT)),candidate_sha256=digest(table_path))
        del teacher,model;gc.collect();torch.cuda.empty_cache()
        wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
        hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
        reference=next(r for r in map(json.loads,(ROOT/'validation/results/opt350_phase4.jsonl').read_text().splitlines())
            if r['status']=='completed' and r['config']['recipe']=='dense')
        assert digest_tensor(wt)==reference['validation_sha256'] and digest_tensor(c4)==reference['heldout_sha256']
        record.update(validation_sha256=digest_tensor(wt),development_c4_sha256=digest_tensor(c4))
        for rho in RATIOS:
            selected=choose(lists,tile_cap(rho));pure=choose([[c for c in choices if len(c['heads'])==16] for choices in lists],tile_cap(rho))
            assert selected['proxy']<=pure['proxy']+1e-12
            model=load_model()
            for choice,block in zip(selected['choices'],model.model.decoder.layers):
                i=choice['block'];info=meta['layers'][i];path=ROOT/info['moment_path']
                assert digest(path)==info['moment_sha256']
                moments=torch.load(path,map_location='cpu',weights_only=True)['h']
                if len(choice['heads'])<16:head_option(block,moments['self_attn.out_proj'].cuda(),choice['heads'])
                if choice['width']<4096:slice_ffn(block,moments['fc2'].cuda(),choice['width'])
                del moments
            shapes={f'{i}.{n}':list(m.weight.shape) for i,b in enumerate(model.model.decoder.layers) for n,m in b.named_modules() if isinstance(m,torch.nn.Linear)}
            tiles=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values());assert tiles==selected['decoder_tiles']
            point={'rho':rho,'choice':selected,'pure_ffn_proxy_control':pure,
                'hardware':{'decoder_tiles':tiles,'shapes':shapes,'heads_per_block':[b.self_attn.num_heads for b in model.model.decoder.layers],
                    'unchanged_head_tiles':1572,'unchanged_embedding_projection_tiles':64},
                'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
            endpoint=CACHE/f'opt350_head_ffn/seed{args.seed}_rho{rho}.pt'
            if endpoint.exists():raise RuntimeError('Preserve structural endpoint')
            torch.save({'decoder_state':{n:t.detach().cpu().clone() for n,t in model.state_dict().items() if n.startswith('model.decoder.layers.')},
                'choice':selected,'launch_sha256':digest(launchpath)},endpoint)
            point.update(endpoint_path=str(endpoint.relative_to(ROOT)),endpoint_sha256=digest(endpoint));record['points'].append(point)
            out.write_text(json.dumps({**record,'status':'checkpoint'},indent=2)+'\n')
            print('OPT350 HEAD RESULT',args.seed,rho,point['validation']['ppl'],point['c4_development']['ppl'],flush=True)
            del model;gc.collect();torch.cuda.empty_cache()
        record.update(status='completed',finished_utc=datetime.now(timezone.utc).isoformat())
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    out.write_text(json.dumps(record,indent=2)+'\n')
    if record['status']!='completed':raise RuntimeError('Head frontier failure retained')


if __name__=='__main__':main()
