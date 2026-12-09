"""Measured-grid quality matching for a conditional scalar-cycle model."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest

path=ROOT/'validation/results/second_model_schedule_v2.json'
raw=json.loads(path.read_text());assert raw['status']=='completed'
for p,sha in {**raw['source_sha256'],**raw['quality_ledger_sha256']}.items():assert digest(ROOT/p)==sha,p
records=raw['records'];dense=raw['dense_quality'];rows=[]
for margin in [.05,.10]:
    for tokens in [1,128,2048]:
        for bw in [64,128,256]:
            subset=[r for r in records if r['tokens']==tokens and r['input_words_per_cycle']==bw]
            original=next(r for r in subset if r['recipe']=='dense')
            chosen={}
            for recipe in ['cc_sensitive','graph_sensitive']:
                candidates=[{'rho':1.,'worst_seed_cycles':original['cycles'],'mean_cycles':original['cycles'],
                             'seeds':[0],'dense_fallback':True,'quality':original['quality']}]
                for rho in sorted(set(r['rho'] for r in subset if r['recipe']==recipe)):
                    group=[r for r in subset if r['recipe']==recipe and r['rho']==rho]
                    assert sorted(r['seed'] for r in group)==[0,1,2]
                    if all(r['quality'][k]<=dense[k]*(1+margin) for r in group for k in dense):
                        candidates.append({'rho':rho,'worst_seed_cycles':max(r['cycles'] for r in group),
                             'mean_cycles':sum(r['cycles'] for r in group)/3,'seeds':[0,1,2],
                             'dense_fallback':False,'quality':{k:max(r['quality'][k] for r in group) for k in dense}})
                chosen[recipe]=min(candidates,key=lambda r:(r['worst_seed_cycles'],r['rho']))
            cc,graph=chosen['cc_sensitive'],chosen['graph_sensitive']
            rows.append({'ppl_margin':margin,'tokens':tokens,'input_words_per_cycle':bw,'choices':chosen,
                         'cc_over_graph_cycles':cc['worst_seed_cycles']/graph['worst_seed_cycles'],
                         'allowed_area_times_clock_premium':graph['worst_seed_cycles']/cc['worst_seed_cycles']-1})
summary={'status':'audited','raw_sha256':digest(path),'summary_source_sha256':digest(Path(__file__)),
         'all_reconstructed_masks_verified':len(raw['mask_checks']),'schedule_scenarios':len(records),
         'frontier_rule':'all three seeds pass both development PPL limits; minimum worst-seed cycles on measured grid',
         'rows':rows,'fresh_quality_evaluations':0,'physical_array_claim':False}
(ROOT/'validation/results/second_model_schedule_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
out=ROOT/'validation/figures/second_model_schedule';out.mkdir(parents=True,exist_ok=True)
fig,axes=plt.subplots(1,2,figsize=(10.5,4.5))
for ax,margin in zip(axes,[.05,.10]):
    for tokens in [1,128,2048]:
        group=[r for r in rows if r['ppl_margin']==margin and r['tokens']==tokens]
        ax.plot([r['input_words_per_cycle'] for r in group],[100*r['allowed_area_times_clock_premium'] for r in group],
                marker='o',label=f'{tokens:,} token(s)')
    ax.axhline(0,color='black',lw=1);ax.set_xticks([64,128,256])
    ax.set_title(f'Every seed within dense +{margin:.0%} PPL')
    ax.set_xlabel('Ideal input delivery (16-bit words / cycle)');ax.set_ylabel('Allowed extra area x clock-period cost (%)')
    ax.grid(alpha=.2);ax.legend(fontsize=8)
fig.suptitle('OPT-350M: quality matching changes the hardware break-even point')
fig.tight_layout();fig.savefig(out/'quality_matched_boundary.png',dpi=180);fig.savefig(out/'quality_matched_boundary.svg');plt.close(fig)
table=['| PPL limit | Tokens | Input words/cycle | CC retention | Graph retention | CC / graph cycles | Allowed extra area x clock cost |',
       '|---|---:|---:|---:|---:|---:|---:|']
for r in rows:
    if r['tokens']==128:continue
    cc=r['choices']['cc_sensitive'];g=r['choices']['graph_sensitive']
    table.append(f"| +{r['ppl_margin']:.0%} | {r['tokens']:,} | {r['input_words_per_cycle']} | {cc['rho']:.1%} | {g['rho']:.1%} | {r['cc_over_graph_cycles']:.5f} | {r['allowed_area_times_clock_premium']:.3%} |")
text='''# OPT-350M quality-matched input-service boundary

This study attaches a specified execution schedule to the existing three-seed
development frontier. It adds no fresh quality measurements. The original
GPU masks were reconstructed and checked byte-for-byte before using their
group layouts. All nine graph budgets, including the previous adaptive 93%,
93.5% and 94% bracket, are included. Adverse seeds are retained.

'''+ '\n'.join(table)+'''

## Reading the result

Retention refers to nominal decoder-linear tile budget. Both embedding
projections and the vocabulary output head are counted in cycles. Every seed
must pass both WikiText and C4 development quality limits; 100% is the dense
fallback. Selection uses the smallest worst-seed cycle cost on the measured
grid. It assumes neither monotonic quality nor an optimal continuous frontier.

The final column is `graph_cycles / cc_cycles - 1`. A positive number is the
maximum additional multiplicative area-times-clock-period cost permitted by
this conditional cycle comparison. A negative number means CC is slower
already. When CC selects dense fallback, no CC selector overhead applies.
This is an area-delay interpretation, not energy or independently fixed area
and latency budgets. Equal throughput per unit area also needs scalable
replication and bandwidth assumptions that have not been measured.

The cycle model assumes serial weight/input phases, an ideal bank-conflict-free
store, no cross-tile activation reuse and a scalar MAC/link advance per cycle.
It omits dynamic attention and nonlinear execution. The comparison currently
uses FFN graph controls; stronger head/FFN or SliceGPT controls may change the
quality frontier. Small-macro overheads do not establish a full-array cost.
Read this as an explicit feasibility boundary, not measured GPU/chip speed.

The first attempt stopped before scheduling because the historical archive
also held a seed-0 75% graph point outside the declared grid. The preserved
extension corrects filtering only. All historical quality outcomes remain.

- [Protocol](SECOND_MODEL_SCHEDULE_PROTOCOL.md)
- [Filtering correction](SECOND_MODEL_SCHEDULE_EXTENSION.md)
- [Exact mask and cycle evidence](results/second_model_schedule_v2.json)
- [Complete frontier calculations](results/second_model_schedule_summary.json)
- [Figure](figures/second_model_schedule/quality_matched_boundary.png)
- [Connected-macro validation protocol](../hardware/WS_TILE_PROTOCOL.md)
'''
(ROOT/'validation/SECOND_MODEL_SCHEDULE_REPORT.md').write_text(text,encoding='utf8')
print('AUDITED SECOND MODEL',summary['all_reconstructed_masks_verified'],summary['schedule_scenarios'])
for r in rows:
    if r['ppl_margin']==.1:print(r['tokens'],r['input_words_per_cycle'],r['choices']['cc_sensitive']['rho'],r['choices']['graph_sensitive']['rho'],r['allowed_area_times_clock_premium'])
