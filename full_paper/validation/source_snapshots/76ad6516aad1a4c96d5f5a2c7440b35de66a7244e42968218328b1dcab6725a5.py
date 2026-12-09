"""Correct operator naming before applying equal final-query optimization."""
import json,math,sys,time,traceback
from collections import Counter
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from hardware.aperiodic_schedule import schedule
from hardware.uniform_issue_schedule import uniform_schedule
from hardware.weight_stationary_schedule import preload_cycles
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

def profile(key,m,n,groups=None):
    if groups is None:groups=[[j] for j in range(n)]
    return {'key':key,'m':m,'n':n,'chunks':[
        {'arities':list(map(len,groups[c:c+128])),
         'mapped':groups[c:c+128]!=[[j] for j in range(c,c+len(groups[c:c+128]))]}
        for c in range(0,len(groups),128)]}

@lru_cache(maxsize=None)
def tile(arities,rows,n,tokens,bw,mapped,cluster):
    stages=math.ceil(rows/cluster)
    a=(uniform_schedule(len(arities),arities[0],stages,tokens,bw) if len(set(arities))==1
       else schedule(arities,stages,tokens,bw))
    p=preload_cycles(rows,arities,n,128,mapped=mapped)
    return a['compute_cycles']+a['calendar_preload_cycles']+p['preload_cycles'],a['activation_words']

def cost(ops,tokens,bw,cluster):
    total=words=0
    for op in ops:
        for rows,count in Counter(min(128,op['m']-r) for r in range(0,op['m'],128)).items():
            for ch in op['chunks']:
                a,b=tile(tuple(ch['arities']),rows,op['n'],tokens,bw,ch['mapped'],cluster)
                total+=count*a;words+=count*b
    return {'cycles':total,'activation_words':words}

def fill_reduction(ops,cluster):
    return sum((rows-math.ceil(rows/cluster))*count*len(op['chunks']) for op in ops
        for rows,count in Counter(min(128,op['m']-r) for r in range(0,op['m'],128)).items())

@lru_cache(maxsize=None)
def attention_head(length,tokens,bw,cluster):
    return cost([profile('qk',length,64),profile('av',64,length)],tokens,bw,cluster)['cycles']

def canonical_key(name):
    return name.split('.layers.',1)[-1].removesuffix('.weight')


def tail_correction(ops,last_block,tokens,bw,cluster,final_query):
    keys={f'{last_block}.{n}' for n in ['self_attn.q_proj','self_attn.out_proj','fc1','fc2',
        'attn_shortcut_Q','mlp_shortcut_Q']} if final_query else set()
    chosen=[op for op in ops if canonical_key(op['key']) in keys|{'lm_head','project_out'}]
    return cost(chosen,1,bw,cluster)['cycles']-cost(chosen,tokens,bw,cluster)['cycles']

def main():
    dest=ROOT/'validation/results/strong_control_schedule_v2.json'
    if dest.exists():raise RuntimeError('Preserve cost extension')
    torch.set_num_threads(2)
    source=['validation/run_strong_control_schedule_v2.py','validation/run_strong_control_schedule.py',
        'validation/STRONG_CONTROL_SCHEDULE_PROTOCOL.md','validation/STRONG_CONTROL_SCHEDULE_EXTENSION.md',
        'tests/test_strong_control_names.py',
        'hardware/uniform_issue_schedule.py','tests/test_uniform_issue_schedule.py','hardware/aperiodic_schedule.py',
        'hardware/weight_stationary_schedule.py','validation/generation_tail.py','tests/test_generation_tail.py',
        'validation/vendor/slicegpt/src/slicegpt/adapters/opt_adapter.py']
    report={'source_sha256':snapshot([ROOT/p for p in source]),'started_unix':time.time(),
        'new_quality_evaluations':0,'source_records_sha256':{},'linear_records':[],'workloads':[],'layouts':{}}
    def read(name):
        p=ROOT/name;report['source_records_sha256'][name]=digest(p)
        return json.loads(p.read_text())
    try:
        prior=read('validation/results/strong_control_schedule.json')
        report['supersedes_inconsistent_matrix_names']=True
        old=read('validation/results/aperiodic_schedule.json');assert old['status']=='completed'
        launch=read('validation/diverse_recovery_launch.json');parent=launch['cc_parent']
        p=ROOT/parent['endpoint_path'];assert digest(p)==parent['endpoint_sha256']
        packed=torch.load(p,map_location='cpu',weights_only=True)
        names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
        layouts={};heads={}
        for mode in ['dense','cc','graph_fine','graph_kl']:
            widths=launch['graph_parents'][mode]['hardware']['allocation'] if mode.startswith('graph') else [3072]*12
            ops=[]
            for i in range(12):
                for n in names:
                    m,k=(widths[i],768) if n=='fc1' else ((768,widths[i]) if n=='fc2' else (768,768))
                    key=f'{i}.{n}';groups=packed[key]['groups'] if mode=='cc' and key in packed else None
                    ops.append(profile(key,m,k,groups))
            layouts[mode]=ops+[profile('lm_head',50272,768)];heads[mode]=[12]*12
        del packed
        head=read('validation/results/head_ffn_baseline.json');assert head['status']=='completed'
        layouts['graph_heads']=[profile(k,*shape) for k,shape in head['hardware']['shapes'].items()]+[profile('lm_head',50272,768)]
        heads['graph_heads']=head['hardware']['heads_per_block'];assert sum(heads['graph_heads'])==114
        p=ROOT/'validation/results/slice_default_control.jsonl';report['source_records_sha256'][str(p.relative_to(ROOT))]=digest(p)
        sliced=next(r for r in map(json.loads,p.read_text().splitlines()) if r['status']=='completed' and r['dimension']==512)
        ops=[]
        for name,shape in sliced['hardware']['shapes'].items():
            if '.layers.' in name:
                key=name.split('.layers.',1)[1].removesuffix('.weight')
                m,n=shape[::-1] if name.endswith('_shortcut_Q') else shape
                ops.append(profile(key,m,n))
            elif name=='lm_head.weight':ops.append(profile('lm_head',*shape))
        assert next(op for op in ops if op['key']=='11.mlp_shortcut_Q')['m']==768
        assert next(op for op in ops if op['key']=='lm_head')['n']==768
        layouts['slice512']=ops;heads['slice512']=[12]*12
        assert sum(math.ceil(op['m']/128)*len(op['chunks']) for op in ops)==6254
        for method,ops in layouts.items():
            report['layouts'][method]=ops
            for tokens in [1,128,2048]:
                for bw in [64,128,256]:
                    if method in ['graph_heads','slice512']:base=cost(ops,tokens,bw,1)
                    else:
                        r=next(r for r in old['records'] if r['mode']==method and r['tokens']==tokens and r['input_words_per_cycle']==bw)
                        base={k:r[k] for k in ['cycles','activation_words']}
                        assert base['activation_words']==tokens*sum(math.ceil(op['m']/128)*sum(sum(ch['arities']) for ch in op['chunks']) for op in ops)
                        assert r['tiles']==sum(math.ceil(op['m']/128)*len(op['chunks']) for op in ops)
                    for cluster in [1,4,8]:
                        a={'cycles':base['cycles']-fill_reduction(ops,cluster),'activation_words':base['activation_words']}
                        report['linear_records'].append({'model':'opt125','method':method,'tokens':tokens,'input_words_per_cycle':bw,'cluster':cluster,**a})
            print('STRONG LINEAR COST',method,flush=True)
        for r in report['linear_records']:
            if r['tokens'] not in [1,128,2048]:continue
            method=r['method'];ops=layouts[method];cluster=r['cluster'];bw=r['input_words_per_cycle']
            for kind,length in ([('decode',128),('decode',2048)] if r['tokens']==1 else [('prefill',r['tokens'])]):
                for final_query in [False,True]:
                    attn=sum(h*attention_head(length,1 if final_query and i==11 else r['tokens'],bw,cluster) for i,h in enumerate(heads[method]))
                    correction=tail_correction(ops,11,r['tokens'],bw,cluster,final_query)
                    report['workloads'].append({'model':'opt125','method':method,'kind':kind,'length':length,
                        'input_words_per_cycle':bw,'cluster':cluster,'final_query_only':final_query,
                        'cycles':r['cycles']+attn+correction,'attention_cycles':attn,'tail_correction':correction,
                        'kv_cache_fp16_words':2*length*64*sum(heads[method])})
        second=read('validation/results/aperiodic_second_model.json');row=read('validation/results/row_broadcast_schedule.json')
        assert second['status']==row['status']=='completed'
        for r in row['records']:
            method=r['recipe'];key='|'.join(map(str,[method,r['rho'],r['seed']]));ops=second['layouts'][key]
            cluster=r['cluster'];bw=r['input_words_per_cycle']
            for kind,length in ([('decode',128),('decode',2048)] if r['tokens']==1 else [('prefill',r['tokens'])]):
                for final_query in [False,True]:
                    attn=16*(23*attention_head(length,r['tokens'],bw,cluster)+attention_head(length,1 if final_query else r['tokens'],bw,cluster))
                    correction=tail_correction(ops,23,r['tokens'],bw,cluster,final_query)
                    report['workloads'].append({'model':'opt350','method':method,'seed':r['seed'],'rho':r['rho'],
                        'kind':kind,'length':length,'input_words_per_cycle':bw,'cluster':cluster,'final_query_only':final_query,
                        'cycles':r['cycles']+attn+correction,'attention_cycles':attn,'tail_correction':correction,
                        'kv_cache_fp16_words':2*length*64*24*16})
        for r in report['workloads']:
            if not r['final_query_only']:
                other=next(x for x in report['workloads'] if x['final_query_only'] and all(x[k]==r[k] for k in ['model','method','kind','length','input_words_per_cycle','cluster']) and x.get('seed')==r.get('seed'))
                assert other['cycles']<=r['cycles']
                if r['kind']=='decode':assert other['cycles']==r['cycles']
        for previous in row['workloads']:
            observed={method:max(x['cycles'] for x in report['workloads'] if x['model']=='opt350'
                and not x['final_query_only'] and x['method']==method and all(x[k]==previous[k]
                for k in ['cluster','kind','length','input_words_per_cycle'])) for method in previous['method_cycles']}
            assert observed==previous['method_cycles']
        assert [x for x in report['workloads'] if x['model']=='opt125']==[x for x in prior['workloads'] if x['model']=='opt125']
        report.update(status='completed',finished_unix=time.time(),main_result_gate=False)
    except Exception as exc:
        report.update(status='failed',error=repr(exc),traceback=traceback.format_exc());traceback.print_exc()
    dest.write_text(json.dumps(report,indent=2)+'\n')
    if report['status']!='completed':raise RuntimeError('Cost extension failure preserved')
    print('STRONG COST COMPLETE',len(report['linear_records']),len(report['workloads']),flush=True)

if __name__=='__main__':main()
