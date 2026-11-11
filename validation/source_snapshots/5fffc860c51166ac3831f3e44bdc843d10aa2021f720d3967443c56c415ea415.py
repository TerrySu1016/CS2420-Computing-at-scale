"""Logical cost extension on previously hash-checked OPT-350M supports."""
import json,math,sys,time
from collections import Counter
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from hardware.aperiodic_schedule import schedule
from hardware.weight_stationary_schedule import preload_cycles
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

@lru_cache(maxsize=None)
def tile(arities,rows,n,tokens,bw,mapped,cluster):
    a=schedule(arities,math.ceil(rows/cluster),tokens,bw)
    p=preload_cycles(rows,arities,n,128,mapped=mapped)
    return a['compute_cycles']+a['calendar_preload_cycles']+p['preload_cycles'],a['activation_words']

def cost(layout,tokens,bw,cluster):
    total=words=0
    for op in layout:
        for rows,count in Counter(min(128,op['m']-r) for r in range(0,op['m'],128)).items():
            for ch in op['chunks']:
                a,b=tile(tuple(ch['arities']),rows,op['n'],tokens,bw,ch['mapped'],cluster)
                total+=count*a;words+=count*b
    return {'cycles':total,'activation_words':words}

@lru_cache(maxsize=None)
def dense(m,n,tokens,bw,cluster):
    op={'m':m,'n':n,'chunks':[{'arities':[1]*min(128,n-c),'mapped':False} for c in range(0,n,128)]}
    return cost([op],tokens,bw,cluster)['cycles']

def main():
    dest=ROOT/'validation/results/row_broadcast_schedule.json'
    if dest.exists():raise RuntimeError('Preserve schedule extension')
    parent=ROOT/'validation/results/aperiodic_second_model.json';old=json.loads(parent.read_text())
    assert old['status']=='completed' and len(old['mask_checks'])==72
    source=['validation/run_row_broadcast_schedule.py','validation/ROW_BROADCAST_SCHEDULE_PROTOCOL.md',
        'hardware/row_broadcast_schedule.py','hardware/aperiodic_schedule.py','hardware/weight_stationary_schedule.py',
        'tests/test_row_broadcast_schedule.py']
    report={'source_sha256':snapshot([ROOT/p for p in source]),'parent_sha256':digest(parent),
        'new_quality_evaluations':0,'records':[],'workloads':[],'started_unix':time.time()}
    for cluster in [1,4,8]:
        for key,layout in old['layouts'].items():
            method,rho,seed=key.split('|')
            for tokens in [1,128,2048]:
                for bw in [64,128,256]:
                    a=cost(layout,tokens,bw,cluster)
                    prior=next(r for r in old['records'] if r['recipe']==method and r['rho']==float(rho) and r['seed']==int(seed) and r['tokens']==tokens and r['input_words_per_cycle']==bw)
                    assert a['activation_words']==prior['activation_words']
                    assert a['cycles']<=prior['cycles']
                    if cluster==1:assert a['cycles']==prior['cycles']
                    report['records'].append({'cluster':cluster,'recipe':method,'rho':float(rho),'seed':int(seed),
                        'tokens':tokens,'input_words_per_cycle':bw,**a})
        for kind in ['prefill','decode']:
            for length in [128,2048]:
                tokens=length if kind=='prefill' else 1
                for bw in [64,128,256]:
                    attention=24*16*(dense(length,64,tokens,bw,cluster)+dense(64,length,tokens,bw,cluster))
                    tails=sum(dense(m,n,1,bw,cluster)-dense(m,n,tokens,bw,cluster) for m,n in [(50272,512),(512,1024)])
                    methods={}
                    for method in ['dense','cc_sensitive','graph_sensitive']:
                        rr=[r for r in report['records'] if r['cluster']==cluster and r['recipe']==method and r['tokens']==tokens and r['input_words_per_cycle']==bw]
                        methods[method]=max(r['cycles'] for r in rr)+attention+tails
                    cc=min(methods['cc_sensitive'],methods['dense']);graph=min(methods['graph_sensitive'],methods['dense'])
                    r={'cluster':cluster,'kind':kind,'length':length,'input_words_per_cycle':bw,'method_cycles':methods,
                       'cc_with_dense_fallback':cc,'graph_with_dense_fallback':graph,'allowed_extra_area_times_clock':graph/cc-1}
                    if cluster==1:
                        prev=next(p for p in old['workloads'] if all(p[k]==r[k] for k in ['kind','length','input_words_per_cycle']))
                        assert cc==prev['cc_with_dense_fallback']['cycles'] and graph==prev['graph_with_dense_fallback']['cycles']
                    report['workloads'].append(r)
        print('BROADCAST SCHEDULE COMPLETE',cluster,flush=True)
    report.update(status='completed',finished_unix=time.time(),main_result_gate=False)
    dest.write_text(json.dumps(report,indent=2)+'\n')
    for r in report['workloads']:print(r['cluster'],r['kind'],r['length'],r['input_words_per_cycle'],r['allowed_extra_area_times_clock'],flush=True)

if __name__=='__main__':main()
