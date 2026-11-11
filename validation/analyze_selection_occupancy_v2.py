"""Reconstruct frozen shared-selection masks and count actual candidate use."""
import itertools,json,math,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.prepare_phase3 import digest
from validation.provenance import snapshot
from validation.run_opt import digest_tensor,CACHE

def expected_distinct(probabilities,decisions):
    assert decisions>=0 and abs(sum(probabilities)-1)<1e-12
    return sum(1-(1-p)**decisions for p in probabilities)

def occupancy(keep,groups,order):
    pairs=[g for g in groups if len(g)==2]
    one=two=words=tiles=0
    for start in range(0,len(keep),128):
        active=keep[order[start:start+128]].any(0)
        words+=int(active.sum());tiles+=1
        if pairs:
            counts=active[torch.tensor(pairs)].sum(1)
            assert torch.all((counts==1)|(counts==2))
            one+=int((counts==1).sum());two+=int((counts==2).sum())
    total=one+two
    return {'pair_row_tiles':total,'one_candidate':one,'two_candidates':two,
            'mean_pair_inputs':(one+2*two)/total if total else None,
            'fraction_pair_input_loads_omitted':one/(2*total) if total else None,
            'all_selected_input_words_per_token':words,'row_tiles':tiles}

@torch.no_grad()
def main():
    dest=ROOT/'validation/results/selection_occupancy_v2.json'
    if dest.exists():raise RuntimeError('Preserve occupancy diagnostic')
    torch.set_num_threads(2)
    ledger=ROOT/'validation/results/direction_a.jsonl'
    raw=[r for r in map(json.loads,ledger.read_text().splitlines()) if r['status']=='completed']
    report={'development_only':True,'new_quality_evaluations':0,'ledger_sha256':digest(ledger),
            'source_sha256':snapshot([Path(__file__),ROOT/'validation/analyze_selection_occupancy.py',ROOT/'validation/SELECTION_OCCUPANCY_PROTOCOL.md',ROOT/'validation/SELECTION_OCCUPANCY_EXTENSION.md']),
            'mask_checks':[],'records':[],'uniform_reference':[]}
    prior_path=ROOT/'validation/results/selection_occupancy.json'
    prior=json.loads(prior_path.read_text())
    assert prior['status']=='failed' and all(r['config']['model']=='opt125' for r in prior['records'])
    assert all(r['matches'] for r in prior['mask_checks'])
    report['records']=prior['records'];report['mask_checks']=prior['mask_checks']
    report['reused_first_model_record_sha256']=digest(prior_path)
    # Independent exhaustive check of the occupancy identity on small spaces.
    for alpha in [2,3]:
        for n in [0,1,2,3,4]:
            direct=sum(len(set(x)) for x in itertools.product(range(alpha),repeat=n))/alpha**n
            assert abs(direct-expected_distinct([1/alpha]*alpha,n))<1e-12
    for alpha in [2,4,8]:
        for k in [1,4,8,16,32,128]:
            report['uniform_reference'].append({'alpha':alpha,'row_tile':128,'k':k,
                'expected_distinct_inputs':expected_distinct([1/alpha]*alpha,128//k)})
    try:
        for model_name,folder,layers in [('opt350','opt-350m',24)]:
            p=CACHE/folder/'pytorch_model.bin'
            state=torch.load(p,map_location='cpu',weights_only=True)
            report.setdefault('model_weight_sha256',{})[model_name]=digest(p)
            selected=[r for r in raw if r['config']['model']==model_name]
            assert selected
            if model_name=='opt125':
                meta=json.loads((CACHE/'phase3/cache_seed0.json').read_text())
                moment_path=ROOT/meta['moment_path']
                assert digest(moment_path)==meta['moment_sha256']
                first_moments=torch.load(moment_path,map_location='cpu',weights_only=True)['h']
            else:meta=json.loads((CACHE/'phase4_opt350/seed0/manifest.json').read_text())
            # A layer cache is shared by every k and clustering variant.
            for i in range(layers):
                key=f'{i}.fc2';w=state[f'decoder.layers.{key}.weight'].half()
                if model_name=='opt125':
                    moment=first_moments[key]
                else:
                    info=meta['layers'][i]
                    moment_path=ROOT/info['moment_path']
                    assert digest(moment_path)==info['moment_sha256']
                    moment=torch.load(moment_path,map_location='cpu',weights_only=True)['h']['fc2']
                score=w.float().abs()*moment.diag().clamp_min(0).sqrt()
                for rec in selected:
                    detail=next((d for d in rec['layers'] if d['key']==key),None)
                    if detail is None:continue
                    k=rec['config']['k'];order=torch.tensor(detail['row_order'],dtype=torch.long)
                    assert sorted(order.tolist())==list(range(len(w)))
                    original=detail['compact']['original_input_indices']
                    groups=[[original[j] for j in g] for g in detail['compact']['groups']]
                    keep=torch.zeros_like(w,dtype=torch.bool)
                    singles=[g[0] for g in groups if len(g)==1]
                    if singles:keep[:,singles]=True
                    pairs=[g for g in groups if len(g)==2]
                    if pairs:
                        pair_index=torch.tensor(pairs,dtype=torch.long)
                        squared=score[:,pair_index].square()
                        for r0 in range(0,len(w),k):
                            rr=order[r0:r0+k]
                            winners=squared[rr].sum(0).argmax(-1)
                            chosen=pair_index.gather(1,winners[:,None]).flatten()
                            keep[rr[:,None],chosen[None,:]]=True
                    actual=digest_tensor(keep);matches=actual==detail['mask_sha256']
                    report['mask_checks'].append({'config':rec['config'],'key':key,'matches':matches,
                                                  'expected':detail['mask_sha256'],'actual':actual})
                    assert matches,(rec['config'],key,'CPU reconstruction differs')
                    assert keep.any(0).nonzero().flatten().tolist()==original
                    report['records'].append({'config':rec['config'],'key':key,'original_shape':list(w.shape),
                        'global_used_inputs':len(original),'globally_removed_inputs':w.shape[1]-len(original),
                        'physical_groups':len(groups),'original_order':occupancy(keep,groups,torch.arange(len(w))),
                        'clustered_order':occupancy(keep,groups,order),
                        'quality':{'wt_ppl':rec['validation']['ppl'],'c4_ppl':rec['c4_heldout']['ppl']}})
                print('OCCUPANCY',model_name,i,flush=True)
            del state
            if model_name=='opt125':del first_moments
        report['status']='completed'
    except Exception as exc:
        report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    dest.write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='completed':raise RuntimeError('Occupancy failure preserved')
    print('OCCUPANCY COMPLETE',len(report['records']),flush=True)

if __name__=='__main__':main()
