"""Write the final bilingual decision only from complete audited evidence."""
import hashlib,json,math
from datetime import datetime,timezone
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'validation/results';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def get(name):return json.loads((R/name).read_text())
def main():
 s=get('directions_screen_summary.json');c=get('direction_c_cost_summary.json');f=get('directions_confirmation_summary.json');h=get('predecode_control_summary.json')
 assert all(x['complete'] for x in [s,c,f,h])
 primary=f['comparisons'][0];lo,hi=primary['conditional_document_ci95'];p=f['ppl']
 improvement=100*(1-primary['paired_ppl_ratio'])
 positive=all(x['interval_upper_below_one'] for x in f['comparisons'] if x.get('primary') and x['ratio_margin']==1.)
 launch=json.loads((ROOT/'validation/directions_confirmation_launch.json').read_text())
 cost=launch['cost_assumptions'];area=cost['packing_area_ratio'];packingcost=6246*area
 hybrid=next(x for x in s['c'] if x['mode']=='hybrid');g=c['control'];cc=next(x for x in s['c'] if x['mode']=='cc')
 gainwt=100*(1-hybrid['after']['validation']/g['after']['validation']['ppl'])
 gainc4=100*(1-hybrid['after']['c4_heldout']/g['after']['c4_heldout']['ppl'])
 verdict='Retain C as the next research direction; its matched-recovery quality advantage confirms on fresh documents.' if positive else 'C is the strongest development lead, but its fresh-document superiority is inconclusive; no direction is promoted as a validated main result.'
 summary={'complete':True,'created_utc':datetime.now(timezone.utc).isoformat(),'recommended_direction':'C',
  'fresh_superiority_confirmed':positive,'usable_75pct_result_demonstrated':f['usable_75pct_result_demonstrated'],
  'verdict':verdict,'fresh_ppl_reduction_pct':improvement,'fresh_ratio_ci95':[lo,hi],
  'gpu_rental_used':False,'models':['OPT-125M','OPT-350M','OPT-1.3B'],
  'full_model_development_records':s['audit_count']+2,
  'fresh_model_evaluations':len(p),'primary_conditional_pipeline_count':1,
  'source_sha256':{str(x.relative_to(ROOT)):sha(x) for x in [R/'directions_screen_summary.json',R/'direction_c_cost_summary.json',R/'directions_confirmation_summary.json',R/'predecode_control_summary.json',Path(__file__)]}}
 (R/'directions_final_decision.json').write_text(json.dumps(summary,indent=2))
 lines=['# Proposal C: four-direction decision','',verdict,'',
  '## What was completed','',
  f"A: 14 complete-model evaluations across OPT-125M/350M. B: dense and four compressed OPT-1.3B evaluations, plus calibration. C: three equal 1M-token recovery runs, all three four-pass endpoints, and two stronger hardware-budget graph controls (fine-grid sensitivity and actual whole-model KL). D: nine compiled-cost choices and three fine-grid graph controls. Total: {summary['full_model_development_records']} audited development model records; repeated initial states and identical D choices are not independent replicates. Finally, {len(p)} frozen models were evaluated on the new 64-document C4 set.",
  'Eight 32-receiver circuits passed independent RTL and mapped-netlist arithmetic simulation. Seven completed global-route measurements. The predecoded direct control failed routing; the original k=8 circuit missed setup timing. Both remain visible and are excluded from eligible area profiles. The earlier tall-layout routing failure is also retained.','',
  '## Direction ranking','',
  '| Direction | Evidence | Decision |','|---|---|---|',
  '| A: shared selection | Every tested contiguous k >= 4 loses the +10% gate in the two models. Clustering at k=8/16 helps little. Macro area is nonmonotonic and does not fall as 1/k. | Retain as a useful negative boundary; do not make strict shared selection the main method. |',
  '| B: scale | At 1.3B both methods pass +5%; CC saves about 1.9% extra static-linear work but paired C4 development PPL-ratio intervals contain one. Eligible k=1 area overhead is about 2.1%. | Keep as external validity evidence, not evidence of a growing net benefit. |',
  '| C: recovery | Packing/hybrid retain their quality lead after equal recovery and the stronger area-budget graph baseline; see the independent check below. No recipe meets both development +10% gates. | Best next direction, restricted to the confirmed quality claim. |',
  '| D: global cost allocator | All three mixed solutions choose the direct architecture and exactly the pure-graph layer choices. All nine choices and three stronger graph controls are evaluated. | No new packing-method gain in this tested candidate family. |','',
  'The hybrid recipe in C is the previous tile-budget allocation followed by fixed-mask recovery. D constructs a new allocation using globally provisioned hardware area and no gradient recovery. Their outcomes answer different comparisons.','',
  '## Selected finding: equal recovery at a common hardware budget','',
  f"The packing/hybrid recipes use 6,246 static-linear tiles. Charging the eligible k=1 macro area ratio {area:.6f} gives cost {packingcost:.4f}. The stronger graph control receives the largest affordable grid point, 6,366 tiles (residual cost difference {100*(packingcost/6366-1):.3f}%). All compressed methods see the same 1,048,576 input tokens / 1,046,528 targets and exactly 256 optimizer updates. This matches data and update count, not exact training FLOPs.",
  'The 75% label refers to decoder-block static-linear tile work: 3,888 / 5,184. Including the unchanged vocabulary matrix gives 6,246 / 7,542 = 82.8% of dense static-linear work. It is not a 25% end-to-end latency reduction. The original dense reference receives no recovery training.','',
  '| Method | WT development PPL | C4 development PPL | Fresh C4 PPL |','|---|---:|---:|---:|',
  f"| Graph, stronger area-budget control | {g['after']['validation']['ppl']:.4f} | {g['after']['c4_heldout']['ppl']:.4f} | {p['graph_area_1m']:.4f} |",
  f"| Pure CC, 1M recovery | {cc['after']['validation']:.4f} | {cc['after']['c4_heldout']:.4f} | {p['cc_1m']:.4f} |",
  f"| Hybrid, 1M recovery | {hybrid['after']['validation']:.4f} | {hybrid['after']['c4_heldout']:.4f} | {p['hybrid_1m']:.4f} |",
  f"| Original dense | 28.8028 | 23.2696 | {p['dense']:.4f} |",'',
  f"The frozen primary hybrid/strong-graph PPL ratio is {primary['paired_ppl_ratio']:.5f}, with paired 95% document interval [{lo:.5f}, {hi:.5f}], corresponding to {improvement:.2f}% lower PPL at the point estimate. This interval is conditional on one fixed calibration/training pipeline. It does not cover future random seeds or other model families.",
  'Both area-budget graph allocators are primary superiority comparators: a quality-advantage confirmation requires beating both. The headline ratio uses the graph allocator selected by its worst-dataset development ratio; the complete confirmation table includes the alternate allocator too.',
  f"Fresh superiority confirmed: **{positive}**. All fresh primary criteria (superiority plus +10% tolerance): **{f['all_primary_criteria_pass']}**. All required quality gates, including both original development datasets: **{f['usable_75pct_result_demonstrated']}**.",
  f"Fresh hybrid/dense PPL is {p['hybrid_1m']/p['dense']:.6f}, or {100*(p['hybrid_1m']/p['dense']-1):.3f}% above dense; its interval is reported in the confirmation report. Do not round this into a +10% pass.",
  'A lower PPL percentage is not an accuracy improvement percentage. The +10% requirement was not relaxed after seeing outcomes. The result is not a demonstrated usable 75% compression point.','',
  '## What recovery does and does not explain','',
  'At equal tiles, the graph baseline improves more in absolute PPL during recovery than CC/hybrid, but starts from a worse model and does not catch up at the tested endpoints. Thus the result is persistence of a quality lead, not faster or intrinsically superior recovery.',
  'The four-pass extension repeats the same 1M-token corpus and is not 4M unique training tokens. It shows that extra repeated-data updates do not automatically close the quality gap to dense. Initial and fixed final states were evaluated; intermediate checkpoints were not selected.',
  'Only retained decoder-block linear weights were trainable. Biases, normalization, embeddings and output head were frozen. The graph baseline prunes coupled FFN channels; the aggressive packing recipes can also pack attention projections. This supports a recipe-level comparison, not a same-layer causal claim about granularity alone.','',
  '## Hardware interpretation','',
  f"The measured eligible independent-selection macro adds {100*(area-1):.3f}% standard-cell area relative to the strongest routed direct control. The conversion-before-selection implementation is a standard circuit transformation, not a new algebraic operation. The predecoded direct control is routing-infeasible in this flow; no area or timing is invented for it.",
  'The common 284 by 2,216 um bank permits internal placement freedom. It is not a routed tall systolic column. All measurements use an ideal clock with its physical wires excluded; CTS, clock area/skew, detailed-route signoff, power, SRAM, input-gather scheduling, and complete-array execution remain unmeasured.',
  'These new packed cases use alpha=2 input candidates; k denotes shared output rows, not the number of input candidates. No alpha=4/8 physical-cost conclusion is established by this screen.',
  'Cost means measured macro area ratio times modeled static-linear tile work, including the output vocabulary matrix. It does not establish actual latency, energy, fixed-die throughput or GPU acceleration. The 350M historical frontier gains about 1.44% under this updated screen, but that reuses development quality outcomes and is not new confirmation.','',
  '## Research position and next bounded test','',
  'The useful research question is now: Does a quality advantage from flexible packing survive a fixed recovery budget and realistic execution costs? This round supports a narrow held-out quality finding, while exposing limits of strict selector sharing and globally cost-aware packing on small models.',
  'Before calling this a publishable main result, replicate C with several calibration/training seeds and a second model; compare against a strong coupled channel/head baseline and recommended SliceGPT settings; use a new diverse recovery corpus with fixed 1M/4M/10M endpoints; evaluate downstream tasks; and validate an executable array/input schedule. Freeze the next comparison before new confirmation data. Do not repeatedly reuse this round\'s fresh documents for model selection.',
  'A sensible next resource step is OPT-350M recovery on a 24 GB GPU, with all methods assigned identical tokens and endpoints. The local 6 GB GPU completed this entire screen, including OPT-1.3B calibration and inference. No rental was needed or purchased. Request a bounded rental budget only when launching the larger recovery replication; no price or completion-time quote is established here.',
  'The original claim that Transformers are easier than CNNs remains unproven. Calibration plus LS is no-gradient compression using data, not zero-data processing. C explicitly uses gradient training. VENOM/tile-wise formats already study shared structure; HSP already contributes mixed-pruning optimization. This round establishes no new generic sparsity format or knapsack algorithm.','',
  '## Evidence map','',
  '- [All development results and curves](validation/DIRECTIONS_SCREEN_REPORT.md)',
  '- [Stronger matched-cost recovery baseline](validation/DIRECTION_C_COST_REPORT.md)',
  '- [Frozen fresh-document confirmation](validation/DIRECTIONS_CONFIRMATION_REPORT.md)',
  '- [Original six hardware cases](validation/SHARED_SELECTION_HW_REPORT.md)',
  '- [Additional circuit control and failed route](validation/PREDECODE_CONTROL_REPORT.md)',
  '- [Cost assumptions and omitted work](validation/DIRECTIONS_COST_INTERPRETATION.md)',
  '- [Primary-literature boundaries](validation/literature/directions_screen_boundaries.md)',
  '- [Machine-readable decision and provenance](validation/results/directions_final_decision.json)','']
 (ROOT/'ProposalC_Directions_Research_Decision.md').write_text('\n'.join(lines),encoding='utf8')
 zh=['# Proposal C: Selecting a direction after testing all four','',
  ('**Retain direction C: column combining or a hybrid method with a small, fixed recovery-training budget. Fresh text confirmed a quality advantage over a strong channel-pruning baseline.**' if positive else '**C is the most promising direction in development, but fresh text has not confirmed a consistent advantage over strong channel pruning. This round has no fully validated main contribution.**'),
  'Retaining this direction means focusing the next round of research on it. Acceptable quality at the 75% budget, fully training-free compression, and measured hardware acceleration remain unproven.','',
  '## Work completed','',
  f"""All four directions were tested in actual experiments, producing {summary['full_model_development_records']} full-model development evaluation records, followed by confirmation of {len(p)} frozen models on 64 fresh held-out documents. Eight hardware circuits passed functional validation, and 7 completed routed-cost measurements. All failures and unfavorable results are retained; earlier slides and reports were not overwritten.""",'',
  '| Direction | Result in plain language | Decision |','|---|---|---|',
  '| A: Share one selection across several rows | Total hardware-area savings were small, while model quality dropped substantially. Clustering similar rows did not recover the loss. | Pause as the main method; retain as a boundary experiment. |',
  '| B: Use a larger model | The 1.3B runs completed locally. The quality advantage did not clearly grow, and additional computational savings did not cover the measured selection overhead. | Retain as a scale comparison. |',
  '| C: Recover under the same training budget | Even after allowing channel pruning more computation to offset packing overhead, the CC/hybrid quality advantage survived fresh-text confirmation. | Most promising direction to continue. |',
  '| D: Choose a hybrid using hardware cost | After fully accounting for selector costs, the allocator chose pure channel pruning at all three budgets. | No additional CC benefit under the current setup. |','',
  '## Results for direction C','',
  'PPL measures the difficulty of predicting text; lower is better. All three compression methods below use the same approximately 1 million tokens and the same number of training updates. The strong channel-pruning baseline is allowed additional computation to offset the hardware overhead of CC.','',
  'The 75% budget refers to static linear tiles inside Transformer blocks. Including the vocabulary output layer, total static linear work is approximately 82.8% of the original. This does not imply a 25% reduction in total model runtime.','',
  '| Method | WT development text | C4 development text | Fresh C4 text |','|---|---:|---:|---:|',
  f"""| Strong channel pruning + recovery | {g['after']['validation']['ppl']:.2f} | {g['after']['c4_heldout']['ppl']:.2f} | {p['graph_area_1m']:.2f} |""",
  f"""| Pure CC + recovery | {cc['after']['validation']:.2f} | {cc['after']['c4_heldout']:.2f} | {p['cc_1m']:.2f} |""",
  f"""| Hybrid + recovery | {hybrid['after']['validation']:.2f} | {hybrid['after']['c4_heldout']:.2f} | {p['hybrid_1m']:.2f} |""",'',
  f"""On fresh text, the frozen hybrid reduces PPL by **{improvement:.2f}%** relative to strong channel pruning; the paired 95% interval for the PPL ratio is **[{lo:.4f}, {hi:.4f}]**. This quantifies document-sampling uncertainty conditional on this calibration and training run. Replication across seeds and models remains untested.""",'',
  '**The main limitation: the best method still fails the original gate requiring PPL to remain within 10% of the dense model on both development datasets.** We therefore cannot claim that only CC is usable at the 75% budget. The supported claim is that it retains better quality under the same recovery budget.',
  f"""The fresh-text result also fails that gate: hybrid PPL is **{100*(p['hybrid_1m']/p['dense']-1):.2f}%** above the original model. Rounding this down does not constitute a pass; the upper endpoint of the paired interval also exceeds 10%.""",
  'Channel pruning recovered more quality during training but did not catch up. We cannot claim that CC recovers faster. Repeating the same data four times did not clearly solve the problem; this was not 4 million fresh training tokens.','',
  '## Relationship to the original idea','',
  'The original idea aimed to show that Transformers are particularly suitable for training-free column combining. Training-free compression, greater suitability for Transformers, and real acceleration each still require evidence. Direction C explicitly permits limited training. It still addresses whether fine-grained CC is worthwhile compared with whole-channel removal, but recovery-training results must not be described as zero-shot compression.',
  'The hybrid in C retains the earlier tile allocation and then trains. D selects methods again using global hardware area and performs no recovery training. Thus a useful hybrid in C and a pure-channel-pruning choice in D are not contradictory.',
  'The novelty claim for A must also be narrow: VENOM and Tile-Wise Sparsity already study shared structure and granularity tradeoffs. Selection granularity cannot simply be presented as a previously unexplored control.','',
  '## GPU resources and next steps','',
  '**This round completed on the local 6 GB GPU, including the 1.3B model, with no rental costs.** Next, focus on C using more diverse fresh training data, multiple calibration/training seeds, another model, and downstream tasks. Do not keep repeating a small training set merely until favorable numbers appear.',
  'A 24 GB GPU would be more suitable for a broader OPT-350M recovery comparison. Fix the token budget, controls, and rental spending limit before arranging it. No compute purchase or rental commitment has been made.',
  'This screening made concrete progress: it ruled out two overly optimistic hypotheses, measured hardware constraints, and tested the most promising quality finding on independent text. It is not yet a fully validated paper demonstrating success on every objective.','',
  '[Research decision and follow-up validation conditions](ProposalC_Directions_Research_Decision.md) | [All development results](validation/DIRECTIONS_SCREEN_REPORT.md) | [Fresh-text confirmation](validation/DIRECTIONS_CONFIRMATION_REPORT.md) | [Matched hardware-budget comparison](validation/DIRECTION_C_COST_REPORT.md)','']
 (ROOT/'ProposalC_Directions_Decision_zh.md').write_text('\n'.join(zh),encoding='utf8')
 # Standalone scientific figure; keep zero-origin bars and literal scope labels.
 fig,axs=plt.subplots(1,2,figsize=(10,4.4),layout='constrained')
 ids=['dense','graph_area_1m','cc_1m','hybrid_1m'];labels=['Original\ndense','Graph\narea budget','Pure CC\n1M recovery','Hybrid\n1M recovery']
 axs[0].bar(labels,[p[i] for i in ids],color=['#999999','#758da4','#4a91a1','#245878'])
 axs[0].set(ylabel='Fresh C4 perplexity (lower is better)',title='Frozen models; 64 new documents')
 axs[1].errorbar([primary['paired_ppl_ratio']],[0],xerr=[[primary['paired_ppl_ratio']-lo],[hi-primary['paired_ppl_ratio']]],fmt='o',capsize=7,color='#245878')
 axs[1].axvline(1,color='gray',ls='--');axs[1].set(yticks=[0],yticklabels=['Hybrid /\nstrong graph'],xlabel='PPL ratio; paired 95% document interval',title='One fixed calibration/training pipeline')
 axs[1].set_ylim(-1,1)
 fig.supxlabel('Compressed models: same 1M tokens and updates; approx. matched area x static-linear work. No measured speedup.',fontsize=9)
 for ext in ['png','pdf']:fig.savefig(ROOT/'validation/figures/directions'/('final_confirmation.'+ext),dpi=180)
 plt.close(fig)
 print(json.dumps(summary))

if __name__=='__main__':main()
