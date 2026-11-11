"""Recount the complete three-seed quality frontier with exact saved layouts."""
import json,math,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from validation.run_opt import digest_tensor
from validation.run_strong_control_schedule_v2 import profile,cost,attention_head,tail_correction
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


def main():
    out=ROOT/'validation/results/opt350_extended_schedule.json'
    if out.exists():raise RuntimeError('Preserve extended schedule attempt')
    torch.set_num_threads(2)
    files=[Path(__file__),ROOT/'validation/OPT350_EXTENDED_COST_PROTOCOL.md',
        ROOT/'validation/run_strong_control_schedule_v2.py',ROOT/'hardware/aperiodic_schedule.py',
        ROOT/'hardware/uniform_issue_schedule.py',ROOT/'hardware/weight_stationary_schedule.py',
        ROOT/'validation/generation_tail.py']
    report={'source_sha256':snapshot(files),'source_records_sha256':{},'started_unix':time.time(),
        'new_quality_evaluations':0,'confirmation_opened':False,'main_result_gate_pass':False,
        'layouts':{},'families':{},'workloads':[],'frontier':[],'mask_checks':[]}
    def read(name,lines=False):
        p=ROOT/name;report['source_records_sha256'][name]=digest(p)
        return list(map(json.loads,p.read_text().splitlines())) if lines else json.loads(p.read_text())
    try:
        quality=read('validation/results/opt350_extended_quality_summary.json');assert quality['status']=='audited'
        old=read('validation/results/aperiodic_second_model.json');assert old['status']=='completed'
        prior=read('validation/results/strong_control_schedule_v2.json');assert prior['status']=='completed'
        families=report['families'];layouts=report['layouts']
        for method,rho in [('dense',1.),('cc_sensitive',.9),('graph_sensitive',.935)]:
            name=f'{method}|{rho}'
            families[name]={'method':method,'rho':rho,'alpha':2 if method.startswith('cc') else 1,
                'eligible':True,'quality_source':'Previously audited three-seed +10% frontier' if method!='dense' else 'Dense reference'}
            for seed in ([0] if method=='dense' else [0,1,2]):
                key=f'{name}|{seed}'
                layouts[key]={'ops':old['layouts'][key],'heads':[16]*24,'family':name,'seed':seed}
        common=[profile('lm_head',50272,512),profile('project_in',1024,512),profile('project_out',512,1024)]
        dense_ops=layouts['dense|1.0|0']['ops']
        group_reference={}
        for stem,method in [('cheap','diagonal_obs_ls'),('batch','obs_parallel')]:
            name=method+'|0.875';family=quality['families'][name]
            families[name]={'method':method,'rho':.875,'alpha':2,'eligible':family['eligible'],
                'quality_rows':family['rows'],'primary_cc_method':method=='obs_parallel'}
            for r in read(f'validation/results/opt350_{stem}_transfer.jsonl',True):
                assert r['status']=='completed';seed=r['config']['seed']
                p=ROOT/r['endpoint_path'];assert digest(p)==r['endpoint_sha256']
                saved=torch.load(p,map_location='cpu',weights_only=True);expected={x['key']:x for x in r['layers']}
                assert len(saved)==len(expected)==24
                ops=[]
                for op in dense_ops:
                    key=op['key']
                    if key not in saved:ops.append(op);continue
                    item=saved[key];w,mask,groups=item['weights'],item['keep'],item['groups']
                    assert list(w.shape)==[op['m'],op['n']] and mask.shape==w.shape
                    assert digest_tensor(mask)==expected[key]['mask_sha256'] and digest_tensor(w)==expected[key]['weight_sha256']
                    assert bool(torch.isfinite(w).all()) and bool(torch.all(w[~mask]==0))
                    assert sorted(j for g in groups for j in g)==list(range(op['n']))
                    assert all(len(g) in [1,2] for g in groups)
                    # Test every selected group, including singletons, in a vectorized gather.
                    flat=torch.tensor([j for g in groups for j in g]);bounds=[];pos=0
                    for g in groups:bounds.append((pos,pos+len(g)));pos+=len(g)
                    ordered=mask[:,flat].to(torch.int16)
                    prefix=torch.nn.functional.pad(ordered.cumsum(1),(1,0))
                    starts=torch.tensor([a for a,b in bounds]);ends=torch.tensor([b for a,b in bounds])
                    assert bool(torch.all(prefix[:,ends]-prefix[:,starts]==1))
                    signature=(seed,key)
                    if signature in group_reference:assert groups==group_reference[signature]
                    else:group_reference[signature]=groups
                    report['mask_checks'].append({'method':method,'seed':seed,'key':key,
                        'mask_sha256':expected[key]['mask_sha256'],'weight_sha256':expected[key]['weight_sha256']})
                    ops.append(profile(key,op['m'],op['n'],groups))
                layouts[f'{name}|{seed}']={'ops':ops,'heads':[16]*24,'family':name,'seed':seed}
                del saved
        for seed in [0,1,2]:
            r=read(f'validation/results/opt350_head_ffn_seed{seed}.json');assert r['status']=='completed'
            for p in r['points']:
                name='heads_ffn|'+str(p['rho']);f=quality['families'][name]
                families[name]={'method':'heads_ffn','rho':p['rho'],'alpha':1,
                    'eligible':f['eligible'],'quality_rows':f['rows']}
                hw=p['hardware'];ops=[profile(k,*shape) for k,shape in hw['shapes'].items()]+common
                assert len(hw['shapes'])==144 and len(hw['heads_per_block'])==24
                layouts[f'{name}|{seed}']={'ops':ops,'heads':hw['heads_per_block'],'family':name,'seed':seed}
        for key,layout in layouts.items():
            ops,heads=layout['ops'],layout['heads'];family=families[layout['family']]
            for cluster in [1,4,8]:
                for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
                    tokens=length if kind=='prefill' else 1
                    for bw in [64,128,256]:
                        linear=cost(ops,tokens,bw,cluster)
                        correction=tail_correction(ops,23,tokens,bw,cluster,True)
                        attn=sum(h*attention_head(length,1 if i==23 else tokens,bw,cluster) for i,h in enumerate(heads))
                        rec={'layout':key,'family':layout['family'],'seed':layout['seed'],'alpha':family['alpha'],
                            'eligible':family['eligible'],'cluster':cluster,'kind':kind,'length':length,
                            'input_words_per_cycle':bw,'cycles':linear['cycles']+correction+attn,
                            'linear_cycles_before_tail':linear['cycles'],'tail_correction':correction,
                            'attention_cycles':attn,'kv_cache_fp16_words':2*length*64*sum(heads)}
                        if family['method'] in ['dense','cc_sensitive','graph_sensitive']:
                            previous=[x for x in prior['workloads'] if x['model']=='opt350' and x['method']==family['method']
                                and x['seed']==layout['seed'] and x['cluster']==cluster and x['kind']==kind
                                and x['length']==length and x['input_words_per_cycle']==bw and x['final_query_only']]
                            assert len(previous)==1 and previous[0]['cycles']==rec['cycles']
                        report['workloads'].append(rec)
            print('EXTENDED COST LAYOUT',key,flush=True)
        for cluster in [1,4,8]:
            for kind,length in [('prefill',128),('prefill',2048),('decode',128),('decode',2048)]:
                for bw in [64,128,256]:
                    choices={1:[],2:[]}
                    for name,f in families.items():
                        if not f['eligible']:continue
                        rr=[r for r in report['workloads'] if r['family']==name and r['cluster']==cluster
                            and r['kind']==kind and r['length']==length and r['input_words_per_cycle']==bw]
                        rr=sorted(rr,key=lambda x:x['seed']);values=[r['cycles'] for r in rr]
                        if f['method']=='dense':values*=3
                        assert len(values)==3
                        choices[f['alpha']].append({'family':name,'cycles':values,'worst_seed_cycles':max(values)})
                    best={a:min(choices[a],key=lambda r:(r['worst_seed_cycles'],r['family'])) for a in [1,2]}
                    allowances=[d/c-1 for d,c in zip(best[1]['cycles'],best[2]['cycles'])]
                    primary=next((r for r in choices[2] if r['family']=='obs_parallel|0.875'),None)
                    report['frontier'].append({'cluster':cluster,'kind':kind,'length':length,'input_words_per_cycle':bw,
                        'direct':best[1],'descriptive_cc_frontier':best[2],'all_eligible_options':choices,
                        'paired_allowable_area_premiums':allowances,'minimum_allowable_area_premium':min(allowances),
                        'primary_batch_cc':primary,'primary_batch_premiums':None if primary is None else
                            [d/c-1 for d,c in zip(best[1]['cycles'],primary['cycles'])]})
        assert len(layouts)==25 and len(report['mask_checks'])==144 and len(report['workloads'])==900
        report.update(status='completed',finished_unix=time.time())
    except Exception as exc:
        report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    out.write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='completed':raise RuntimeError('Extended schedule failure retained')
    print('OPT350 EXTENDED SCHEDULE COMPLETE',len(report['workloads']),flush=True)


if __name__=='__main__':main()
