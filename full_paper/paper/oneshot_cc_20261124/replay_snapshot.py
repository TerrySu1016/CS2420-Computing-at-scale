"""Standard-library-only verification of the portable numerical snapshot."""
import hashlib
import json
import math
from pathlib import Path

HERE=Path(__file__).resolve().parent
DATA=HERE/'data'
def load(p):return json.loads(p.read_text(encoding='utf-8'))
checks=0
for name,rec in load(DATA/'release_manifest.json').items():
    p=HERE/name
    assert p.stat().st_size==rec['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256'],name
    checks+=1
metrics=0
def walk(x):
    global metrics
    if not isinstance(x,dict):return
    if 'window_nll' in x and 'ppl' in x:
        a=x['window_nll'];assert a and all(math.isfinite(v) for v in a)
        assert math.isclose(math.exp(sum(a)/len(a)),x['ppl'],rel_tol=1e-10)
        metrics+=1
    for v in x.values():
        if isinstance(v,dict):walk(v)
for r in load(DATA/'language_window_losses.json'):walk(r['evaluations'])
vision=load(DATA/'vision_paired_predictions.json')
for r in vision:
    correct=[int(p==t) for p,t in zip(r['predictions'],r['labels'])]
    assert correct==r['correct'] and len(correct)==r['images']
    assert math.isclose(sum(correct)/len(correct),r['accuracy'],rel_tol=1e-12)
    assert r['gradient_steps']==0
for r in load(DATA/'vision_quality.json'):
    raw=[x for x in vision if x['model']==r['model'] and x['method']==r['method'] and float(x['target_mac_saving'])==r['target_mac_saving']]
    assert len(raw)==2 and math.isclose(sum(x['accuracy'] for x in raw)/2,r['mean_accuracy'],rel_tol=1e-12)
piqa=load(DATA/'piqa_paired_correctness.json');published={r['method']:r for r in load(DATA/'piqa.json')}
for r in piqa:
    assert len(r['samples'])==1838
    for metric in ('acc','acc_norm'):
        n=sum(v[metric] for v in r['samples'])
        assert n==published[r['method']]['correct'][metric]
    ids=[tuple(x[k] for k in ['doc_id','doc_hash','prompt_hash','target_hash']) for x in r['samples']]
    assert ids==[tuple(x[k] for k in ['doc_id','doc_hash','prompt_hash','target_hash']) for x in piqa[0]['samples']]
for row in load(DATA/'piqa_contrasts.json'):
    a=next(r['samples'] for r in piqa if r['method']==row['candidate'])
    b=next(r['samples'] for r in piqa if r['method']==row['reference'])
    delta=100*sum(x[row['metric']]-y[row['metric']] for x,y in zip(a,b))/1838
    assert math.isclose(delta,row['difference_percentage_points'],abs_tol=1e-10)
cycles=load(DATA/'rtl_cycles.json')
for r in cycles:
    fields=['initial_psum_cycles','map_cycles','weight_cycles','fill_control_cycles','source_word_cycles','source_stall_cycles','run_cycles','output_cycles']
    assert sum(r[k] for k in fields)==r['total_cycles']
for pair in load(DATA/'rtl_pairs.json'):
    dense,cc=[next(r for r in cycles if r['id']==pair['id'] and r['cc']==mode) for mode in (False,True)]
    assert dense['final_output_sha256']==cc['final_output_sha256']
    assert dense['total_cycles']==pair['dense_cycles'] and cc['total_cycles']==pair['cc_cycles']
result=dict(status='passed',release_hashes=checks,perplexities_replayed=metrics,
    vision_endpoints=len(vision),vision_predictions=sum(r['images'] for r in vision),
    piqa_endpoints=len(piqa),rtl_component_sums=len(cycles),paired_table_replay=True,new_gpu_or_eda_execution=False)
(DATA/'snapshot_replay.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
