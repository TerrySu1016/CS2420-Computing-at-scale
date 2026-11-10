"""Construct actual compiled candidates before HSP-style resource allocation."""
import argparse,json,math,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch,numpy as np,pandas as pd
from transformers import OPTForCausalLM,AutoTokenizer
from ccpack.shared_selection import shared_mask,shared_ls
from ccpack.torch_methods import channel_ls
from ccpack.producer_compaction import compact_ffn
from validation.run_phase3 import load_cache,mean_kl
from validation.run_phase4_curves import slice_ffn
from validation.run_opt import CACHE,digest_tensor,evaluate,prepare_tokens
from validation.prepare_phase3 import digest
from validation.hardware_cost_profiles import measured_profiles
LAUNCH=ROOT/'validation/direction_d_launch_v5.json';LEDGER=ROOT/'validation/results/direction_d.jsonl'
WIDTHS=[2816,2304,1536];KS=[1,4,8,16,32]
FIXED_TILES=1728+2358;DENSE_TILES=7542
FIXED_BITS=16*(12*4*768*768+50272*768)
DENSE_FFN_BITS=16*2*768*3072
DEST=CACHE/'direction_d';DEST.mkdir(exist_ok=True)

def code_check():
    launch=json.loads(LAUNCH.read_text())
    for n,h in launch['source_sha256'].items():assert digest(ROOT/n)==h,n
    return launch

def bit_cost(c,g):
    return c['value_bits']+c.get('map_bits',0)+c.get('flag_bits',0)+(math.ceil(768/g)*c.get('paired_groups',0) if c['kind']=='cc' else 0)

@torch.no_grad()
def make_candidates(seed=0):
    launch=code_check();path=DEST/f'candidates_seed{seed}.json'
    if path.exists():
        cache=json.loads(path.read_text())
        if cache.get('complete'):
            if cache['launch_sha256']!=digest(LAUNCH):
                reused=launch['candidate_reuse']
                assert seed==reused['seed'] and digest(path)==reused['cache_sha256']
                assert cache['launch_sha256']==reused['parent_launch_sha256']
            return cache
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
    meta,moments=load_cache(seed);lists=[]
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    _,tokens,_=prepare_tokens(tokenizer,seed,128,2048)
    assert digest_tensor(tokens)==meta['calibration_sha256']
    inputs=tokens[:4]
    teacher=[model(ids[None,:].to('cuda'),use_cache=False).logits[0,:-1].cpu() for ids in inputs]
    for i,b in enumerate(model.model.decoder.layers):
        w=b.fc2.weight.detach().clone();h=moments[f'{i}.fc2'].to('cuda');score=w.float().abs()*h.diag().clamp_min(0).sqrt()
        energy=float(((w.float()@h)*w.float()).sum())
        options=[{'id':f'{i}_dense','block':i,'kind':'dense','tiles':288,'proxy':0.,'value_bits':DENSE_FFN_BITS}]
        for width in WIDTHS:
            importance=w.float().norm(dim=0)*h.diag().clamp_min(0).sqrt()
            indices=torch.argsort(importance,descending=True,stable=True)[:width]
            recovered=channel_ls(w,h,indices);delta=recovered.float()-w.float()
            loss=max(0.,float(((delta@h)*delta).sum()))/max(energy,1e-20)
            old_fc1,old_fc2=b.fc1,b.fc2
            try:
                sliced=slice_ffn(b,h,width)
                assert sliced['selected_indices_sha256']==digest_tensor(indices)
                raw_kl=mean_kl(model,teacher,inputs)
            finally:b.fc1,b.fc2=old_fc1,old_fc2
            options.append({'id':f'{i}_graph_{width}','block':i,'kind':'graph','width':width,
                            'tiles':12*(width//128),'proxy':max(0.,raw_kl),'raw_model_kl':raw_kl,
                            'local_nmse':loss,'value_bits':16*2*768*width,
                            'selected_indices_sha256':digest_tensor(indices)})
            for k in KS:
                groups,keep,order=shared_mask(score,meta['pairs'][f'{i}.fc2'],width,k)
                updated,diag=shared_ls(w,h,keep,order,k);delta=updated.float()-w.float()
                loss=max(0.,float(((delta@h)*delta).sum()))/max(energy,1e-20)
                try:
                    b.fc2.weight.copy_(updated)
                    raw_kl=mean_kl(model,teacher,inputs)
                finally:b.fc2.weight.copy_(w)
                used=keep.any(dim=0);producers=int(used.sum())
                paired=sum(int(used[g].sum())==2 for g in groups)
                c={'id':f'{i}_cc_{width}_k{k}','block':i,'kind':'cc','groups':width,'k':k,
                   'producer_width':producers,'tiles':6*(math.ceil(producers/128)+width//128),
                   'proxy':max(0.,raw_kl),'raw_model_kl':raw_kl,'local_nmse':loss,
                   'value_bits':16*768*(producers+width),
                   'map_bits':producers*math.ceil(math.log2(max(2,producers))),
                   'flag_bits':len(groups),'paired_groups':paired,'mask_sha256':digest_tensor(keep),
                   'updated_weight_sha256':digest_tensor(updated),'solver':diag}
                assert bit_cost(c,1)<=DENSE_FFN_BITS
                options.append(c)
        lists.append(options)
        path.write_text(json.dumps({'complete':False,'seed':seed,'launch_sha256':digest(LAUNCH),'lists':lists},indent=2))
        print('D candidates',seed,i,len(options),flush=True)
    result={'complete':True,'seed':seed,'launch_sha256':digest(LAUNCH),'calibration_sha256':meta['calibration_sha256'],
            'lists':lists,'source_sha256':launch['source_sha256'],
            'score':'KL(dense || one actual candidate layer), four fixed calibration sequences; sum across layers',
            'scoring_token_sha256':digest_tensor(inputs)}
    path.write_text(json.dumps(result,indent=2));return result

def allocate(candidates,mode,rho,profiles):
    alternatives=[]
    for g,area in profiles.items():
        if mode=='graph' and g!=0:continue
        if mode=='cc' and g==0:continue
        cap=math.floor(rho*DENSE_TILES/area+1e-9)-FIXED_TILES
        dp={0:(0.,[])}
        for options in candidates['lists']:
            allowed=[c for c in options if c['kind']=='dense' or
                     (c['kind']=='graph' and mode!='cc') or
                     (c['kind']=='cc' and mode!='graph' and g>0 and c['k']>=g)]
            nxt={}
            for used,(loss,path) in dp.items():
                for c in allowed:
                    total=used+c['tiles'];score=loss+c['proxy']
                    if total<=cap and (total not in nxt or score<nxt[total][0]-1e-15):nxt[total]=(score,path+[c])
            dp=nxt
        if not dp:continue
        used,(loss,choices)=min(dp.items(),key=lambda x:(x[1][0],x[0]))
        bits=FIXED_BITS+sum(bit_cost(c,max(1,g)) for c in choices)
        assert bits<=FIXED_BITS+12*DENSE_FFN_BITS
        actual=(used+FIXED_TILES)*area
        assert actual<=rho*DENSE_TILES+1e-8
        alternatives.append({'architecture_k':g,'area_ratio':area,'tiles':used+FIXED_TILES,
                             'block_tiles':used+1728,'area_adjusted_tiles':actual,'linear_storage_bits':bits,
                             'proxy':loss,'choices':choices})
    if not alternatives:return None
    return min(alternatives,key=lambda x:(x['proxy'],x['area_adjusted_tiles'],x['architecture_k']))

def profiles():
    return measured_profiles(ROOT)['area_ratios']

@torch.no_grad()
def evaluate_choice(choice,seed,wt,c4):
    model=OPTForCausalLM.from_pretrained(CACHE/'opt-125m',local_files_only=True,torch_dtype=torch.float16,attn_implementation='eager').eval().to('cuda')
    model.config.use_cache=False;meta,moments=load_cache(seed)
    actual=FIXED_TILES;details=[]
    for c,b in zip(choice['choices'],model.model.decoder.layers):
        i=c['block'];h=moments[f'{i}.fc2'].to('cuda')
        if c['kind']=='graph':
            record=slice_ffn(b,h,c['width']);assert record['selected_indices_sha256']==c['selected_indices_sha256']
        elif c['kind']=='cc':
            w=b.fc2.weight.detach();score=w.float().abs()*h.diag().clamp_min(0).sqrt()
            groups,keep,order=shared_mask(score,meta['pairs'][f'{i}.fc2'],c['groups'],c['k'])
            updated,_=shared_ls(w,h,keep,order,c['k'])
            assert digest_tensor(keep)==c['mask_sha256'] and digest_tensor(updated)==c['updated_weight_sha256']
            b.fc2.weight.copy_(updated);record=compact_ffn(b,groups,keep)
            assert record['width']==c['producer_width']
        else:record={}
        groups=c['groups'] if c['kind']=='cc' else b.fc2.in_features
        tiles=math.ceil(b.fc1.out_features/128)*6+6*math.ceil(groups/128)
        assert tiles==c['tiles'];actual+=tiles;details.append({'id':c['id'],**record})
    assert actual==choice['tiles']
    return {'validation':evaluate(model,wt,2048),'c4_heldout':evaluate(model,c4.reshape(1,-1),2048),'layers':details}

def main():
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--seed',type=int,default=0);args=p.parse_args()
    torch.set_num_threads(4);torch.manual_seed(args.seed);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    launch=code_check();candidates=make_candidates(args.seed)
    if args.prepare:return
    # The independent CPU circuit control may finish after the original six
    # measurements. No D choice is evaluated before all declared profiles exist.
    while True:
        pending=[json.loads(p.read_text()) for p in (ROOT/'validation/results/predecode_control_hw').glob('*/record.json')]
        if len(pending)==2 and all(r['status'] in ['completed','physical_failed'] for r in pending):break
        time.sleep(15)
    evidence=measured_profiles(ROOT);prof=evidence['area_ratios']
    tokenizer=AutoTokenizer.from_pretrained(CACHE/'opt-125m',local_files_only=True,use_fast=False)
    wt=tokenizer('\n\n'.join(pd.read_parquet(CACHE/'wikitext2/validation.parquet')['text']),return_tensors='pt').input_ids
    hold=json.loads((ROOT/'validation/phase3_holdout.json').read_text());c4=torch.load(ROOT/hold['token_path'],weights_only=True)
    selections=[{'mode':mode,'rho':rho,'choice':allocate(candidates,mode,rho,prof)} for rho in [.9,.92,.94] for mode in ['graph','cc','mixed']]
    for s in selections:
        if s['choice'] is not None:
            s['choice']['architecture_implementation']=evidence['selected_implementations'][s['choice']['architecture_k']]['family']
    choice_path=DEST/f'choices_seed{args.seed}.json'
    if choice_path.exists():assert json.loads(choice_path.read_text())['selections']==selections
    else:choice_path.write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),'profiles':prof,'profile_evidence':evidence,'selections':selections},indent=2))
    for selection in selections:
        config={'seed':args.seed,'mode':selection['mode'],'rho':selection['rho']}
        old=[json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
        if any(r['config']==config and r['status'] in ['completed','infeasible'] for r in old):continue
        rec={'config':config,'started_utc':datetime.now(timezone.utc).isoformat(),'choice':selection['choice'],
             'selection_sha256':digest(choice_path),'launch_sha256':digest(LAUNCH),'source_sha256':launch['source_sha256'],
             'candidate_sha256':digest(DEST/f'candidates_seed{args.seed}.json'),'validation_sha256':digest_tensor(wt),
             'heldout_sha256':digest_tensor(c4),'development_only':True}
        try:
            if selection['choice'] is None:rec['status']='infeasible'
            else:
                rec.update(evaluate_choice(selection['choice'],args.seed,wt,c4));rec['status']='completed'
                print('D RESULT',config,rec['validation']['ppl'],rec['c4_heldout']['ppl'],flush=True)
        except Exception as e:rec.update(status='failed',error=repr(e),traceback=traceback.format_exc());traceback.print_exc()
        finally:
            rec['finished_utc']=datetime.now(timezone.utc).isoformat()
            with LEDGER.open('a') as f:f.write(json.dumps(rec)+'\n')
        if rec['status']=='failed':raise RuntimeError('Retained failed D evaluation')

if __name__=='__main__':main()
