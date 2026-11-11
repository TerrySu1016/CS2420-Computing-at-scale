"""Join audited input occupancy to the previously completed quality screen."""
import collections,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from validation.provenance import snapshot

path=ROOT/'validation/results/selection_occupancy_v2.json'
raw=json.loads(path.read_text());assert raw['status']=='completed'
assert len(raw['mask_checks'])==252 and all(x['matches'] for x in raw['mask_checks'])
assert len(raw['records'])==252
aggregate=collections.defaultdict(collections.Counter);quality={}
for rec in raw['records']:
    config=rec['config'];key=(config['model'],config['k'],config['cluster'])
    quality[key]=rec['quality']
    for ordering in ['original_order','clustered_order']:
        a=rec[ordering];target=aggregate[key+(ordering,)]
        # A globally removed member collapses an original pair into a singleton
        # in the packed map. Include that original pair as one-input in every
        # row tile, instead of conditioning only on surviving two-way pairs.
        collapsed=rec['globally_removed_inputs']*a['row_tiles']
        target['one']+=a['one_candidate']+collapsed
        target['two']+=a['two_candidates']
        target['input_words']+=a['all_selected_input_words_per_token']
        target['global_removed']+=rec['globally_removed_inputs']
        target['dense_fc2_input_words']+=rec['original_shape'][1]*a['row_tiles']
rows=[]
for key,a in sorted(aggregate.items()):
    model,k,cluster,ordering=key;total=a['one']+a['two']
    rows.append({'model':model,'k':k,'cluster':cluster,'row_execution':ordering,
        'original_pair_row_tiles':total,'one_candidate_pairs':a['one'],'two_candidate_pairs':a['two'],
        'mean_inputs_per_original_pair':(a['one']+2*a['two'])/total,
        'pair_load_fraction_omitted':a['one']/(2*total),
        'fc2_input_words_per_token':a['input_words'],'dense_fc2_input_words':a['dense_fc2_input_words'],
        'fc2_input_ratio_to_dense':a['input_words']/a['dense_fc2_input_words'],
        'globally_removed_ffn_producers':a['global_removed'],**quality[(model,k,cluster)]})
for model in ['opt125','opt350']:
    assert len({r['original_pair_row_tiles'] for r in rows if r['model']==model})==1
summary={'status':'audited','support_hash_matches':252,'new_quality_evaluations':0,
    'diagnostic_sha256':digest(path),'source_sha256':snapshot([Path(__file__)]),'rows':rows,
    'scope':'FC2 support-service counts on 128-row tiles; original direction-A development quality; clustered placement unpriced.',
    'original_pair_definition':'Globally collapsed pairs are included as one-input pairs; remaining singleton groups are not original pairs.'}
(ROOT/'validation/results/selection_occupancy_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
out=ROOT/'validation/figures/selection_occupancy';out.mkdir(parents=True,exist_ok=True)
fig,axes=plt.subplots(1,2,figsize=(10.5,4.3))
for ax,model,title in zip(axes,['opt125','opt350'],['OPT-125M, original 87.5% budget','OPT-350M, original 90% budget']):
    rr=[r for r in rows if r['model']==model and not r['cluster'] and r['row_execution']=='original_order']
    ax.plot([r['fc2_input_ratio_to_dense'] for r in rr],[r['wt_ppl'] for r in rr],marker='o',label='Consecutive row sharing')
    for r in rr:ax.annotate('k='+str(r['k']),(r['fc2_input_ratio_to_dense'],r['wt_ppl']),xytext=(4,4),textcoords='offset points',fontsize=8)
    rr=[r for r in rows if r['model']==model and r['cluster'] and r['row_execution']=='clustered_order']
    ax.scatter([r['fc2_input_ratio_to_dense'] for r in rr],[r['wt_ppl'] for r in rr],marker='x',color='darkorange',label='Clustered k=8,16 (scatter unpriced)')
    ax.set_title(title);ax.set_xlabel('FC2 input words / original dense FC2 words');ax.set_ylabel('WikiText-2 validation PPL')
    ax.grid(alpha=.2);ax.margins(.18);ax.legend(fontsize=7)
fig.suptitle('Less input service comes with quality loss in the tested shared masks')
fig.tight_layout();fig.savefig(out/'quality_service.png',dpi=180);fig.savefig(out/'quality_service.svg');plt.close(fig)
table=['| Model | k | Row clustering | Inputs per original pair | FC2 input / dense | WT PPL | C4 PPL |',
       '|---|---:|---|---:|---:|---:|---:|']
for r in rows:
    if r['row_execution']!='clustered_order':continue
    table.append(f"| {r['model']} | {r['k']} | {r['cluster']} | {r['mean_inputs_per_original_pair']:.5f} | {r['fc2_input_ratio_to_dense']:.5f} | {r['wt_ppl']:.5f} | {r['c4_ppl']:.5f} |")
text='''# Selection occupancy explains a quality/service tradeoff

All 252 reconstructed masks match the previously recorded GPU mask hashes.
This audit generates no new quality measurements: it joins actual selected
input identities to the completed direction-A development screen. The original
350M checkpoint-prefix failure and the successful extension remain available.

'''+ '\n'.join(table)+'''

## What the counts establish

For OPT-350M at k=1, almost every original pair requires both input candidates
across a 128-row tile. Its FC2 input service is therefore almost unchanged
despite the reduced number of stored weight columns. The 125M model contains
more globally redundant FFN producers, and the audit includes their exact
elimination. It would be incorrect to claim no input reduction on every model.

Increasing shared selection reduces actual input service, including global
producer elimination, but the already measured quality becomes worse. Row
clustering has limited quality benefit in these cases and does not restore the
original k=1 result. This supports a tradeoff in these fixed masks and budgets;
it does not establish an optimal frontier or rule out other grouping methods.

The mean uses **original pairs**. A pair whose unused candidate is globally
eliminated still counts as a one-input pair in each row tile. Counting only
surviving two-way pairs would condition away exactly the easiest savings.
The raw diagnostic also exposes those post-compaction counts. Total input
words include ordinary singleton groups. These FC2 counts do not include
FC1 savings, other layers, memory layout, banking, clock timing or scatter.

## Elementary reference identity

With n independent decisions over candidates with probabilities p_j,
E[distinct candidates] = sum_j (1 - (1-p_j)^n). This follows by summing the
indicator that each candidate occurs at least once. Uniform alpha-way choices
give alpha * (1 - (1-1/alpha)^n). Sharing every k rows yields n=R/k when k
divides R. For R=128, alpha=2, k=16, the uniform reference is 1.9921875 inputs,
even though selector storage needs only one bit per sixteen rows.

Actual selectors are neither uniform nor assumed independent. The measured
counts differ substantially from this reference, especially when a candidate
is never selected anywhere. The identity is a standard occupancy argument,
not a novel theorem and not a fitted predictor of these models.

For an interface serving B input words per cycle without cross-tile multicast,
the measured necessary input words imply a volume lower bound divided by B.
That lower bound remains separate from a feasible cycle schedule and from
area, power or end-to-end latency. The [service-bound study](INPUT_SERVICE_BOUND.md)
states the additional assumptions for its particular impossibility result.

- [Protocol](SELECTION_OCCUPANCY_PROTOCOL.md)
- [Checkpoint-prefix extension](SELECTION_OCCUPANCY_EXTENSION.md)
- [252 exact mask checks](results/selection_occupancy_v2.json)
- [Audited counts, both row orders](results/selection_occupancy_summary.json)
- [Quality/service plot](figures/selection_occupancy/quality_service.png)
'''
(ROOT/'validation/SELECTION_OCCUPANCY_REPORT.md').write_text(text,encoding='utf8')
print('OCCUPANCY AUDIT COMPLETE',len(rows))
