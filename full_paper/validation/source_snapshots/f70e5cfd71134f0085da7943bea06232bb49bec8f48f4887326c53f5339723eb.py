"""Fixed quality-passing 350M layouts under the nonuniform-start scheduler."""
import json,math,sys,time,traceback
from collections import Counter
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from ccpack.moderate import partial_pairs
from hardware.aperiodic_schedule import schedule
from hardware.weight_stationary_schedule import preload_cycles
from validation.run_opt import CACHE,digest_tensor
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

@lru_cache(maxsize=None)
def tile(arities,rows,n,tokens,bw,mapped):
    a=schedule(arities,rows,tokens,bw);p=preload_cycles(rows,arities,n,128,mapped=mapped)
    return (a['compute_cycles']+a['calendar_preload_cycles']+p['preload_cycles'],
            a['periodic_compute_cycles']+p['preload_cycles'],a['activation_words'],a['calendar_words'])

def profile(key,m,n,groups=None):
    if groups is None:groups=[[j] for j in range(n)]
    return {'key':key,'m':m,'n':n,'chunks':[
        {'arities':list(map(len,groups[c:c+128])),
         'mapped':groups[c:c+128]!=[[j] for j in range(c,c+len(groups[c:c+128]))]}
        for c in range(0,len(groups),128)]}

def cost(layout,tokens,bw):
    total=[0]*4
    for op in layout:
        for rows,count in Counter(min(128,op['m']-r) for r in range(0,op['m'],128)).items():
            for chunk in op['chunks']:
                values=tile(tuple(chunk['arities']),rows,op['n'],tokens,bw,chunk['mapped'])
                total=[a+count*b for a,b in zip(total,values)]
    return dict(zip(['cycles','periodic_cycles','activation_words','calendar_words'],total))

@lru_cache(maxsize=None)
def dense_matrix(m,n,tokens,bw):return cost([profile('matrix',m,n)],tokens,bw)

def main():
    destination=ROOT/'validation/results/aperiodic_second_model.json'
    if destination.exists():raise RuntimeError('Preserve second-model schedule attempt')
    torch.set_num_threads(2);start=time.perf_counter()
    sources=['validation/run_aperiodic_second_model.py','validation/APERIODIC_SECOND_MODEL_PROTOCOL.md',
        'hardware/aperiodic_schedule.py','hardware/APERIODIC_ISSUE_PROTOCOL.md',
        'hardware/weight_stationary_schedule.py','ccpack/moderate.py','tests/test_aperiodic_schedule.py']
    report={'source_sha256':snapshot([ROOT/p for p in sources]),'new_quality_evaluations':0,
        'records':[],'mask_checks':[],'workloads':[],'layouts':{}}
    try:
        raw_path=ROOT/'validation/results/second_model_schedule_v2.json';old=json.loads(raw_path.read_text())
        assert old['status']=='completed';report['periodic_results_sha256']=digest(raw_path)
        quality=[]
        for stem in ['opt350_phase4','opt350_refined','followup350_mild','followup350_bracket']:
            p=ROOT/f'validation/results/{stem}.jsonl'
            quality.extend(r for r in map(json.loads,p.read_text().splitlines()) if r['status']=='completed')
            report.setdefault('quality_ledger_sha256',{})[stem]=digest(p)
        selected={}
        for r in quality:
            c=r['config'];key=(c['recipe'],c['rho'],c['seed'])
            if c['seed'] in [0,1,2] and ((c['recipe']=='cc_sensitive' and c['rho']==.9) or (c['recipe']=='graph_sensitive' and c['rho']==.935)):
                if key in selected:assert r['validation']['ppl']==selected[key]['validation']['ppl']
                selected[key]=r
        assert len(selected)==6
        dense_quality=old['dense_quality'];report['dense_quality']=dense_quality
        for r in selected.values():assert all(r[k]['ppl']<=1.1*dense_quality[k] for k in dense_quality)
        state_path=CACHE/'opt-350m/pytorch_model.bin';state=torch.load(state_path,map_location='cpu',weights_only=True)
        report['model_weight_sha256']=digest(state_path)
        names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
        common=[profile('lm_head',50272,512),profile('project_in',1024,512),profile('project_out',512,1024)]
        layouts={('dense',1.,0):[profile(f'{i}.{n}',*state[f'decoder.layers.{i}.{n}.weight'].shape)
            for i in range(24) for n in names]+common}
        for seed in [0,1,2]:
            key=('cc_sensitive',.9,seed);parent=selected[key];layout=[]
            meta_path=CACHE/f'phase4_opt350/seed{seed}/manifest.json';meta=json.loads(meta_path.read_text())
            report.setdefault('calibration_manifest_sha256',{})[str(seed)]=digest(meta_path)
            expected={r['key']:r['mask_sha256'] for r in parent['layers']}
            for i,info in enumerate(meta['layers']):
                p=ROOT/info['moment_path'];assert digest(p)==info['moment_sha256']
                moments=torch.load(p,map_location='cpu',weights_only=True)['h']
                for name in names:
                    op=f'{i}.{name}';w=state[f'decoder.layers.{op}.weight'].half();m,n=w.shape;count=parent['allocation'][op]
                    if count<n:
                        score=w.float().abs()*moments[name].diag().clamp_min(0).sqrt()
                        groups,keep=partial_pairs(score,info['pairs'][name],count)
                        assert digest_tensor(keep)==expected[op],(seed,op)
                        report['mask_checks'].append({'seed':seed,'key':op,'mask_sha256':expected[op]})
                    else:groups=None
                    layout.append(profile(op,m,n,groups))
                print('APERIODIC LAYOUT',seed,i,flush=True)
            layouts[key]=layout+common
            graph=('graph_sensitive',.935,seed)
            layouts[graph]=[profile(op,*shape) for op,shape in selected[graph]['hardware']['block_shapes'].items()]+common
        del state
        assert len(report['mask_checks'])==72
        for key,layout in layouts.items():
            report['layouts']['|'.join(map(str,key))]=layout
            for tokens in [1,128,2048]:
                for bw in [64,128,256]:
                    result=cost(layout,tokens,bw)
                    original=next(r for r in old['records'] if (r['recipe'],r['rho'],r['seed'])==key and r['tokens']==tokens and r['input_words_per_cycle']==bw)
                    assert result['periodic_cycles']==original['cycles'] and result['activation_words']==original['activation_words']
                    assert result['cycles']<=result['periodic_cycles']
                    report['records'].append({'recipe':key[0],'rho':key[1],'seed':key[2],'tokens':tokens,'input_words_per_cycle':bw,**result})
            print('APERIODIC MODEL',key,flush=True)
        for kind in ['prefill','decode']:
            for length in [128,2048]:
                tokens=length if kind=='prefill' else 1
                for bw in [64,128,256]:
                    attention={k:24*16*(dense_matrix(length,64,tokens,bw)[k]+dense_matrix(64,length,tokens,bw)[k]) for k in ['cycles','periodic_cycles']}
                    tails={k:sum(dense_matrix(m,n,1,bw)[k]-dense_matrix(m,n,tokens,bw)[k] for m,n in [(50272,512),(512,1024)]) for k in attention}
                    methods={}
                    for method in ['dense','cc_sensitive','graph_sensitive']:
                        rr=[r for r in report['records'] if r['recipe']==method and r['tokens']==tokens and r['input_words_per_cycle']==bw]
                        methods[method]={k:max(r[k] for r in rr)+attention[k]+tails[k] for k in attention}
                    cc={k:min(methods['cc_sensitive'][k],methods['dense'][k]) for k in attention}
                    graph={k:min(methods['graph_sensitive'][k],methods['dense'][k]) for k in attention}
                    report['workloads'].append({'kind':kind,'length':length,'input_words_per_cycle':bw,
                        'method_costs':methods,'cc_with_dense_fallback':cc,'graph_with_dense_fallback':graph,
                        'allowed_extra_area_times_clock':{k:graph[k]/cc[k]-1 for k in attention},
                        'attention_cycles':attention,'last_token_tail_correction':tails})
        report['status']='completed'
    except Exception as exc:
        report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    report['elapsed_seconds']=time.perf_counter()-start;destination.write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='completed':raise RuntimeError('Second-model scheduling failure preserved')
    print('APERIODIC 350 COMPLETE',len(report['records']),len(report['workloads']),flush=True)
    for r in report['workloads']:print(r['kind'],r['length'],r['input_words_per_cycle'],r['allowed_extra_area_times_clock'],flush=True)

if __name__=='__main__':main()
