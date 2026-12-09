"""Extend the established graph candidate family with physically removed heads."""
import copy,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from transformers import AutoTokenizer,OPTForCausalLM
from ccpack.attention_compaction import compact_opt_heads
from ccpack.dual_ls import row_ls_dual
from validation.run_opt import CACHE,prepare_tokens,digest_tensor,evaluate
from validation.run_phase3 import load_cache,mean_kl
from validation.run_phase4_curves import slice_ffn
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


@torch.no_grad()
def head_option(block,h,kept):
    width=block.self_attn.head_dim
    indices=torch.tensor([head*width+j for head in kept for j in range(width)],device=h.device)
    weight=block.self_attn.out_proj.weight.detach()
    mask=torch.zeros_like(weight,dtype=torch.bool);mask[:,indices]=True
    updated,diagnostic=row_ls_dual(weight,h,mask,return_diagnostics=True)
    assert diagnostic['kept_kkt_relative_residual']<1e-4
    compact_opt_heads(block.self_attn,kept,updated)
    return diagnostic


def choose(lists,cap):
    # Tiles include the attention and FFN matrices; vocabulary is unchanged.
    dp={0:(0.,[])}
    for choices in lists:
        nxt={}
        for used,(score,path) in dp.items():
            for item in choices:
                total=used+item['decoder_tiles'];value=score+item['proxy']
                if total<=cap and (total not in nxt or value<nxt[total][0]):nxt[total]=(value,path+[item])
        dp=nxt
    if not dp:raise RuntimeError('No feasible graph allocation')
    tiles,(score,path)=min(dp.items(),key=lambda p:(p[1][0],p[0]))
    return {'decoder_tiles':tiles,'proxy':score,'choices':path}


@torch.no_grad()
def main():
    destination=ROOT/'validation/results/head_ffn_baseline.json'
    if destination.exists():raise RuntimeError('Preserve head baseline attempt')
    torch.set_num_threads(4);torch.manual_seed(0);np.random.seed(0)
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    source_files=[Path(__file__),ROOT/'ccpack/attention_compaction.py',ROOT/'tests/test_attention_compaction.py',
                  ROOT/'tests/test_head_ffn_allocator.py',
                  ROOT/'validation/HEAD_FFN_BASELINE_PROTOCOL.md',ROOT/'validation/run_phase3.py',
                  ROOT/'validation/run_phase4_curves.py',ROOT/'ccpack/dual_ls.py',ROOT/'validation/run_opt.py']
    record={'started_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':snapshot(source_files),
            'development_only':True,'gradient_recovery':False,'config':{'mode':'graph_heads','seed':0,'decoder_tile_cap':4008}}
    try:
        candidate_path=CACHE/'direction_d/candidates_seed0.json'
        candidates=json.loads(candidate_path.read_text())
        expected=json.loads((ROOT/'validation/direction_c_kl_launch.json').read_text())['selection_candidate_cache_sha256']
        assert digest(candidate_path)==expected
        meta,moments=load_cache(0)
        tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
        _,calibration,info=prepare_tokens(tokenizer,0,128,2048)
        assert meta['calibration_sha256']==info['token_sha256']==candidates['calibration_sha256']
        inputs=calibration[:4]
        assert digest_tensor(inputs)==candidates['scoring_token_sha256']
        record['ffn_candidate_file_sha256']=expected;record['calibration_sha256']=info['token_sha256']
        model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,
                    torch_dtype=torch.float16,attn_implementation='eager').eval().cuda();model.config.use_cache=False
        teacher=[model(ids[None,:].cuda(),use_cache=False).logits[0,:-1].detach().cpu() for ids in inputs]
        lists=[];head_candidates=[]
        start=time.perf_counter()
        with torch.no_grad():
            for i,block in enumerate(model.model.decoder.layers):
                h=moments[f'{i}.self_attn.out_proj'].cuda()
                score=(block.self_attn.out_proj.weight.float().square()*h.diag()[None,:]).reshape(768,12,64).sum((0,2))
                order=torch.argsort(score,stable=True).cpu().tolist()
                alternatives=[{'heads':list(range(12)),'head_proxy':0.,'removed_heads':0}]
                original=block.self_attn
                for removed in [2,4,6]:
                    kept=sorted(set(range(12))-set(order[:removed]))
                    try:
                        block.self_attn=copy.deepcopy(original)
                        solver=head_option(block,h,kept)
                        error=max(0.,mean_kl(model,teacher,inputs))
                        alternatives.append({'heads':kept,'head_proxy':error,'removed_heads':removed,'solver':solver})
                    finally:block.self_attn=original
                    print('HEAD CANDIDATE',i,removed,error,flush=True)
                head_candidates.append(alternatives)
                ffn=[x for x in candidates['lists'][i] if x['kind'] in ['dense','graph']]
                combined=[]
                for f in ffn:
                    for a in alternatives:
                        combined.append({'block':i,'width':f.get('width',3072),'heads':a['heads'],
                            'decoder_tiles':144-12*a['removed_heads']+f['tiles'],
                            'proxy':f['proxy']+a['head_proxy'],'ffn_proxy':f['proxy'],'head_proxy':a['head_proxy']})
                lists.append(combined)
            chosen=choose(lists,4008)
            pure=choose([[x for x in ls if len(x['heads'])==12] for ls in lists],4008)
            assert chosen['proxy']<=pure['proxy']+1e-12
            record['choice']=chosen;record['pure_ffn_proxy_control']=pure
            record['head_candidates']=head_candidates;record['candidate_scoring_seconds']=time.perf_counter()-start
            for choice,block in zip(chosen['choices'],model.model.decoder.layers):
                i=choice['block']
                if len(choice['heads'])<12:head_option(block,moments[f'{i}.self_attn.out_proj'].cuda(),choice['heads'])
                if choice['width']<3072:slice_ffn(block,moments[f'{i}.fc2'].cuda(),choice['width'])
            shapes={f'{i}.{n}':list(m.weight.shape) for i,b in enumerate(model.model.decoder.layers) for n,m in b.named_modules() if isinstance(m,torch.nn.Linear)}
            tiles=sum(math.ceil(m/128)*math.ceil(n/128) for m,n in shapes.values())
            assert tiles==chosen['decoder_tiles']
            record['hardware']={'tiles':tiles,'head_tiles':2358,'linear_total_tiles':tiles+2358,
                                'shapes':shapes,'heads_per_block':[b.self_attn.num_heads for b in model.model.decoder.layers],
                                'dynamic_attention_and_kv_cost_omitted':True}
            wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
            hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
            record['after']={'validation':evaluate(model,wt,2048),'c4_development':evaluate(model,c4.reshape(1,-1),2048)}
            record['validation_sha256']=digest_tensor(wt);record['development_c4_sha256']=digest_tensor(c4)
            path=CACHE/'diverse_recovery/head_ffn_initial.pt'
            if path.exists():raise RuntimeError('Preserve head baseline checkpoint')
            torch.save({'decoder_state':{n:t.cpu().clone() for n,t in model.state_dict().items() if n.startswith('model.decoder.layers.')},
                        'choice':chosen},path)
            record.update(endpoint_path=str(path.relative_to(ROOT)),endpoint_sha256=digest(path),status='completed')
            print('HEAD FFN RESULT',{k:v['ppl'] for k,v in record['after'].items()},record['hardware']['heads_per_block'],flush=True)
    except Exception as exc:
        record.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    finally:
        record['finished_utc']=datetime.now(timezone.utc).isoformat()
        destination.write_text(json.dumps(record,indent=2)+'\n')
    if record['status']!='completed':raise RuntimeError('Head baseline failure retained')


if __name__=='__main__':main()
