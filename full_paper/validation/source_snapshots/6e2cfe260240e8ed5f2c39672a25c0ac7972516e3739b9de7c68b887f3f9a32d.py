"""Actual-weight checks and matched first-model nonuniform-issue accounting."""
import json,math,sys,time
from collections import Counter
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import torch
from hardware.aperiodic_schedule import schedule,execute
from hardware.weight_stationary_schedule import pack_matrix,preload_cycles
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

@lru_cache(maxsize=None)
def tile(arities,rows,tokens,bw):return schedule(arities,rows,tokens,bw)

def main():
    destination=ROOT/'validation/results/aperiodic_schedule.json'
    if destination.exists():raise RuntimeError('Preserve schedule experiment')
    torch.set_num_threads(2);start=time.perf_counter()
    launch_path=ROOT/'validation/diverse_recovery_launch.json';launch=json.loads(launch_path.read_text())
    parent=launch['cc_parent'];assert digest(ROOT/parent['endpoint_path'])==parent['endpoint_sha256']
    state=torch.load(ROOT/parent['endpoint_path'],map_location='cpu',weights_only=True)
    source=['validation/run_aperiodic_schedule.py','hardware/aperiodic_schedule.py','hardware/weight_stationary_schedule.py',
            'hardware/APERIODIC_ISSUE_PROTOCOL.md','tests/test_aperiodic_schedule.py']
    report={'source_sha256':snapshot([ROOT/p for p in source]),'parent_endpoint_sha256':parent['endpoint_sha256'],
        'launch_sha256':digest(launch_path),'new_quality_evaluations':0,'checks':[],'records':[]}
    previous_path=ROOT/'validation/results/array_schedule.json';previous=json.loads(previous_path.read_text())
    assert previous['status']=='completed';report['periodic_results_sha256']=digest(previous_path)
    for key in ['0.self_attn.q_proj','0.self_attn.k_proj','0.self_attn.out_proj','0.fc2']:
        item=state[key];original=item['groups'][:16];columns=[c for g in original for c in g]
        remap={old:new for new,old in enumerate(columns)};groups=[[remap[c] for c in g] for g in original]
        w=item['weights'][:8,columns].double().numpy();keep=item['keep'][:8,columns].numpy()
        packed,selected=pack_matrix(w,groups,keep);x=np.random.default_rng(242133).normal(size=(33,len(columns)))
        for bw in [8,16,32]:
            observed,cost=execute(packed,selected,groups,x,bw)
            error=float(np.abs(observed-x@w.T).max());assert error<1e-10
            report['checks'].append({'key':key,'input_words_per_cycle':bw,'max_abs_error':error,**cost})
    names=['self_attn.k_proj','self_attn.v_proj','self_attn.q_proj','self_attn.out_proj','fc1','fc2']
    models={}
    for mode in ['dense','cc','graph_fine','graph_kl']:
        widths=launch['graph_parents'][mode]['hardware']['allocation'] if mode.startswith('graph') else [3072]*12
        specs=[]
        for i in range(12):
            for name in names:
                m,n=(widths[i],768) if name=='fc1' else ((768,widths[i]) if name=='fc2' else (768,768))
                key=f'{i}.{name}';groups=state[key]['groups'] if mode=='cc' and key in state else [[j] for j in range(n)]
                specs.append((key,m,n,groups))
        specs.append(('lm_head',50272,768,[[j] for j in range(768)]));models[mode]=specs
    for tokens in [1,16,128,2048]:
        for bw in [64,128,256]:
            for mode,specs in models.items():
                cycles=old_cycles=words=calwords=nonuniform=total_tiles=0
                for key,m,n,groups in specs:
                    rr=Counter(min(128,m-r0) for r0 in range(0,m,128))
                    for c0 in range(0,len(groups),128):
                        chunk=groups[c0:c0+128];arities=tuple(map(len,chunk))
                        mapped=chunk!=[[j] for j in range(c0,c0+len(chunk))]
                        for rows,count in rr.items():
                            a=tile(arities,rows,tokens,bw)
                            p=preload_cycles(rows,arities,n,128,mapped=mapped)
                            cycles+=count*(a['compute_cycles']+a['calendar_preload_cycles']+p['preload_cycles'])
                            old_cycles+=count*(a['periodic_compute_cycles']+p['preload_cycles'])
                            words+=count*a['activation_words'];calwords+=count*a['calendar_words'];total_tiles+=count
                            nonuniform+=count*int(a['calendar_bits']>0)
                old=next(r for r in previous['records'] if r['mode']==mode and r['tokens']==tokens and r['input_words_per_cycle']==bw)
                assert old_cycles==old['serial_preload_linear_cycles']
                assert words==old['activation_words'] and total_tiles==old['static_linear_tiles'] and cycles<=old_cycles
                rec={'mode':mode,'tokens':tokens,'input_words_per_cycle':bw,'cycles':cycles,'periodic_cycles':old_cycles,
                    'cycle_ratio_to_periodic':cycles/old_cycles,'activation_words':words,'calendar_words':calwords,
                    'tiles':total_tiles,'nonuniform_calendar_tiles':nonuniform}
                report['records'].append(rec);print('APERIODIC',mode,tokens,bw,cycles,rec['cycle_ratio_to_periodic'],flush=True)
    report.update(status='completed',elapsed_seconds=time.perf_counter()-start,
        scope='Finite logical schedule including start-calendar preload; physical controller and memory banking unmeasured.')
    destination.write_text(json.dumps(report,indent=2)+'\n')
    print('APERIODIC COMPLETE',len(report['checks']),len(report['records']),flush=True)

if __name__=='__main__':main()
