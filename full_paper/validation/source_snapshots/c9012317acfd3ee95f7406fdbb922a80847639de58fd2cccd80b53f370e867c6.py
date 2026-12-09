"""Explicit generation-head frequency and attention-product cost extension."""
import json,math,sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from hardware.weight_stationary_schedule import schedule_cost,preload_cycles
from validation.prepare_phase3 import digest
from validation.provenance import snapshot


@lru_cache(maxsize=None)
def matrix(m,n,tokens,bw):
    total=0
    rr=Counter(min(128,m-r) for r in range(0,m,128))
    cc=Counter(min(128,n-c) for c in range(0,n,128))
    for rows,rc in rr.items():
        for cols,nc in cc.items():
            arities=(1,)*cols
            total+=rc*nc*(schedule_cost(arities,rows,tokens,bw)['compute_cycles']+
                           preload_cycles(rows,arities,n,128,mapped=False)['preload_cycles'])
    return total


def main():
    destination=ROOT/'validation/results/generation_workload_cost.json'
    if destination.exists():raise RuntimeError('Preserve workload analysis')
    parent_path=ROOT/'validation/results/second_model_schedule_summary.json'
    parent=json.loads(parent_path.read_text());assert parent['status']=='audited'
    raw_path=ROOT/'validation/results/second_model_schedule_v2.json'
    assert digest(raw_path)==parent['raw_sha256']
    rows=[]
    for kind in ['prefill','decode']:
        for length in [128,2048]:
            tokens=length if kind=='prefill' else 1
            for p in parent['rows']:
                if p['tokens']!=tokens:continue
                bw=p['input_words_per_cycle'];heads=24*16;head_dim=64
                attention=heads*(matrix(length,head_dim,tokens,bw)+matrix(head_dim,length,tokens,bw))
                head_all=matrix(50272,512,tokens,bw);head_last=matrix(50272,512,1,bw)
                costs={k:v['worst_seed_cycles']-head_all+head_last+attention for k,v in p['choices'].items()}
                assert min(costs.values())>0
                rows.append({'kind':kind,'length':length,'ppl_margin':p['ppl_margin'],
                     'input_words_per_cycle':bw,'choices':p['choices'],'linear_head_frequency_correction':head_last-head_all,
                     'attention_product_cycles':attention,'matrix_cycles':costs,
                     'allowed_extra_area_times_clock':costs['graph_sensitive']/costs['cc_sensitive']-1,
                     'kv_cache_bytes_per_sequence':2*24*16*64*length*2,
                     'head_counts_per_layer':[16]*24})
    sources=[Path(__file__),ROOT/'validation/GENERATION_WORKLOAD_PROTOCOL.md',ROOT/'hardware/weight_stationary_schedule.py']
    record={'status':'completed','source_sha256':snapshot(sources),'parent_summary_sha256':digest(parent_path),
            'raw_schedule_sha256':digest(raw_path),'rows':rows,'model':'facebook/opt-350m',
            'scope':'Unfused matrix-work model; not measured full inference latency or energy.'}
    destination.write_text(json.dumps(record,indent=2)+'\n')
    lines=['# Generation workload accounting on the OPT-350M frontier','',
           'The all-token scoring schedule and generation prefill have different vocabulary-head frequencies. This extension also charges attention matrix products. All quality observations are the existing development results.','',
           '| Workload | Prompt / total KV length | Input words/cycle | CC retention | Graph retention | Allowed extra area x clock cost, +10% PPL gate |',
           '|---|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['ppl_margin']!=.1:continue
        c=r['choices'];lines.append(f"| {r['kind']} | {r['length']} | {r['input_words_per_cycle']} | {c['cc_sensitive']['rho']:.1%} | {c['graph_sensitive']['rho']:.1%} | {r['allowed_extra_area_times_clock']:.3%} |")
    lines+=['','A positive margin is a conditional area-delay budget, not a measured speedup. Full square QK/AV products are charged for prefill, followed by masking; this is an unfused mapping and does not model triangular skipping or FlashAttention. Decode includes the current token in total KV length. All methods here retain sixteen heads in each of 24 layers.','',
            'Softmax, masks, norms, activations, residuals, memory banks/ports and off-chip transfers are omitted. Equal omitted work would dilute positive relative savings. The new head/FFN baseline must also receive its head-dependent attention and KV reduction; an FFN-only comparison cannot stand in for that control.','',
            'Changing a common vocabulary-head term or adding common attention work cannot change which measured point minimizes cycles within one method; it changes the relative cost margin. The original all-seed, two-dataset quality gate and exact group-layout audits remain in force.','',
            '[Protocol](GENERATION_WORKLOAD_PROTOCOL.md) | [All calculations](results/generation_workload_cost.json) | [Original quality-matched schedule](SECOND_MODEL_SCHEDULE_REPORT.md)']
    (ROOT/'validation/GENERATION_WORKLOAD_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('GENERATION WORKLOADS',len(rows))
    for r in rows:
        if r['ppl_margin']==.1:print(r['kind'],r['length'],r['input_words_per_cycle'],r['allowed_extra_area_times_clock'])


if __name__=='__main__':main()
