"""Audit all declared runs and produce complete, failure-inclusive reports."""
import hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest


def read(path):return [json.loads(s) for s in (ROOT/path).read_text().splitlines()]
launch_path=ROOT/'validation/cheap_finalist_launch.json';launch=json.loads(launch_path.read_text())
screen=read('validation/results/cheap_screen.jsonl')+read('validation/results/conditional_extension.jsonl')
builds=read(launch['build_ledger']);evaluations=read(launch['evaluation_ledger']);transfer=read('validation/results/cheap_transfer.jsonl')
assert len(screen)==7 and len(builds)==3 and len(evaluations)==12 and len(transfer)==2
assert all(r['status']=='completed' for r in screen+builds+evaluations+transfer)
for name,sha in {**launch['source_sha256'],**launch['asset_sha256']}.items():assert digest(ROOT/name)==sha,name
assert digest(ROOT/'validation/results/cheap_screen.jsonl')==launch['development_ledger_sha256']
assert digest(ROOT/'validation/results/conditional_extension.jsonl')==launch['extension_ledger_sha256']
for r in screen+builds+transfer:assert digest(ROOT/r['endpoint_path'])==r['endpoint_sha256']
for r in evaluations:assert r['launch_sha256']==digest(launch_path) and r['confirmation_sha256']==launch['confirmation']['token_sha256']
for r in screen:
    for key in ['validation','development_c4']:
        assert np.isfinite(r[key]['window_nll']).all()
        assert abs(math.exp(np.mean(r[key]['window_nll']))-r[key]['ppl'])<1e-8
for r in evaluations:
    assert len(r['confirmation']['window_nll'])==64
    assert abs(math.exp(np.mean(r['confirmation']['window_nll']))-r['confirmation']['ppl'])<1e-8
base=next(r for r in screen if r['config']['method']=='score_ls')
selected=next(r for r in screen if r['config']['method']==launch['finalist'])
assert all(selected[k]['ppl']<base[k]['ppl'] for k in ['validation','development_c4'])
assert selected['compression_seconds']<=3*base['compression_seconds']
hardware_keys=['tiles','value_bits','selector_bits','map_bits','group_size_flag_bits']
assert all(selected['hardware'][k]==base['hardware'][k] for k in hardware_keys)
old=read('validation/results/ls_selection.jsonl')
costs=old+[selected]+builds
rng=np.random.default_rng(launch['bootstrap_seed']);indices=rng.integers(0,64,size=(20000,64))
comparisons=[]
for rho in [.875,.75]:
    losses={}
    for method in ['score_ls','select_ls',launch['finalist']]:
        losses[method]=np.array([next(r for r in evaluations if r['config']=={'method':method,'rho':rho,'seed':seed})['confirmation']['window_nll'] for seed in [0,1]])
    ref=losses['score_ls'];candidate=losses[launch['finalist']];expensive=losses['select_ls']
    delta=(candidate-ref).mean(0);draws=delta[indices].mean(1)
    interval=np.exp(np.quantile(draws,[.0125,.9875]));ratio=float(np.exp(delta.mean()))
    per_seed=np.exp((candidate-ref).mean(1))
    old_gain=float((ref-expensive).mean());new_gain=float((ref-candidate).mean())
    seconds={method:np.mean([next(r for r in costs if r['config']=={'method':method,'rho':rho,'seed':seed})['compression_seconds'] for seed in [0,1]]) for method in losses}
    positive=bool(interval[1]<1 and (per_seed<1).all())
    retention=new_gain/old_gain if old_gain>0 else None
    comparisons.append({'rho':rho,'geometric_mean_ppl':{k:float(np.exp(v.mean())) for k,v in losses.items()},
        'candidate_baseline_ratio':ratio,'candidate_baseline_ci97_5':interval.tolist(),'seed_ratios':per_seed.tolist(),
        'positive':positive,'retained_expensive_nll_gain':retention,'mean_compression_seconds':seconds,
        'compression_vs_baseline':seconds[launch['finalist']]/seconds['score_ls'],
        'speedup_vs_expensive_stage':seconds['select_ls']/seconds[launch['finalist']],
        'practical_target_passed':bool(retention is not None and retention>=.8 and seconds[launch['finalist']]<=3*seconds['score_ls']),
        'candidate_vs_expensive_seed_ratios':np.exp((candidate-expensive).mean(1)).tolist()})
tb=next(r for r in transfer if r['config']['method']=='score_ls');tc=next(r for r in transfer if r['config']['method']==launch['finalist'])
assert tb['hardware']['tiles']==tc['hardware']['tiles'] and tb['hardware']['effective_shapes']==tc['hardware']['effective_shapes']
td=np.array(tc['confirmation']['window_nll'])-np.array(tb['confirmation']['window_nll'])
tci=np.exp(np.quantile(td[indices].mean(1),[.025,.975]))
transfer_summary={'model':'OPT-350M','rho':.9,'seed':0,'baseline_ppl':tb['confirmation']['ppl'],
    'candidate_ppl':tc['confirmation']['ppl'],'ratio':float(np.exp(td.mean())),
    'exploratory_ci95':tci.tolist(),'baseline_compression_seconds':tb['compression_seconds'],
    'candidate_compression_seconds':tc['compression_seconds'],'tiles':tb['hardware']['tiles'],
    'full_static_linear_tiles':tb['hardware']['tiles']+tb['hardware']['unchanged_linear_tiles']}
summary={'complete':True,'finalist':launch['finalist'],'launch_sha256':digest(launch_path),
    'counts':{'development_full_models':7,'followup_builds':3,'fresh_endpoint_evaluations':12,'transfer_models':2},
    'comparisons':comparisons,'transfer':transfer_summary,'all_primary_budgets_positive':all(x['positive'] for x in comparisons),
    'all_practical_targets_passed':all(x['practical_target_passed'] for x in comparisons),
    'all_successes_and_failures_reported':True,'algorithmic_novelty_established':False,
    'peak_MiB':max(r.get('peak_MiB',0) for r in screen+builds+transfer),
    'source_and_endpoint_hash_audits_passed':True}
destination=ROOT/'validation/results/cheap_selection_summary.json';destination.write_text(json.dumps(summary,indent=2))

fig,axes=plt.subplots(1,2,figsize=(12.5,4.8),layout='constrained')
labels={'score_ls':'Score + LS','parallel_all':'Batch from score','diagonal_obs':'OBS score + LS',
    'pair_basis':'Pair add/sub basis','group_sparsegpt':'Group SparseGPT + LS',
    'conditional_groups':'OBS group placement','obs_parallel':'Batch from OBS','select_ls':'Expensive exact search'}
for i,r in enumerate(screen):
    name=r['config']['method'];x=r['compression_seconds'];y=r['development_c4']['ppl']
    axes[0].scatter(x,y,s=65 if name==launch['finalist'] else 32,label=labels[name])
    if name==launch['finalist']:
        axes[0].annotate('Finalist',(x,y),xytext=(7,-4),textcoords='offset points',fontsize=9,fontweight='bold')
old0=next(r for r in old if r['config']=={'method':'select_ls','rho':.75,'seed':0})
axes[0].scatter(old0['compression_seconds'],old0['development_c4']['ppl'],marker='x',color='black')
axes[0].annotate('Previous search',(old0['compression_seconds'],old0['development_c4']['ppl']),xytext=(-85,10),textcoords='offset points',fontsize=8)
axes[0].set(xscale='log',xlabel='Compression stage seconds (log; cached moments)',ylabel='Development C4 PPL (lower is better)',title='OPT-125M, 75% decoder tile budget')
axes[0].grid(alpha=.2)
axes[0].legend(loc='upper right',fontsize=7,framealpha=.85)
for i,c in enumerate(comparisons):
    improvement=100*(1-c['candidate_baseline_ratio']);lo,hi=c['candidate_baseline_ci97_5']
    axes[1].errorbar(i,improvement,yerr=[[improvement-100*(1-hi)],[100*(1-lo)-improvement]],fmt='o',capsize=5,color='#2166ac')
axes[1].axhline(0,color='gray',lw=1);axes[1].set_xticks([0,1],['87.5%','75%'])
axes[1].set(xlim=(-.4,1.4),xlabel='Decoder linear tile budget',ylabel='Fresh C4 PPL reduction vs score + LS (%)',title='Two fixed calibration seeds; paired 97.5% CI')
axes[1].grid(axis='y',alpha=.2)
folder=ROOT/'validation/figures/cheap_selection';folder.mkdir(parents=True,exist_ok=True)
fig.savefig(folder/'comparison.png',dpi=180);fig.savefig(folder/'comparison.pdf');plt.close(fig)

table=['| Method | WT validation PPL | Development C4 PPL | Compression seconds |','|---|---:|---:|---:|']
for r in screen:table.append(f"| {labels[r['config']['method']]} | {r['validation']['ppl']:.5f} | {r['development_c4']['ppl']:.5f} | {r['compression_seconds']:.2f} |")
fresh=['| Budget | Score + LS | Expensive search | Finalist | Finalist / score ratio (97.5% CI) |','|---|---:|---:|---:|---|']
for c in comparisons:
    p=c['geometric_mean_ppl'];ci=c['candidate_baseline_ci97_5']
    fresh.append(f"| {100*c['rho']:.1f}% | {p['score_ls']:.5f} | {p['select_ls']:.5f} | {p[launch['finalist']]:.5f} | {c['candidate_baseline_ratio']:.6f} [{ci[0]:.6f}, {ci[1]:.6f}] |")
notes=[]
for c in comparisons:
    notes.append(f"- {100*c['rho']:.1f}%: seed PPL ratios {c['seed_ratios']}; positive criterion **{c['positive']}**. Retained expensive-search NLL gain {100*c['retained_expensive_nll_gain']:.1f}%; compression multiplier vs baseline {c['compression_vs_baseline']:.2f}x; practical target **{c['practical_target_passed']}**.")
report=f'''# Cheap CC selection: completed follow-up

Finalist: **{labels[launch['finalist']]}** (`{launch['finalist']}`). Seven full-model development alternatives, three follow-up builds, twelve fresh endpoint evaluations and two OPT-350M transfer runs completed. No gradient recovery was used. All methods are reported below.

## Development screen (OPT-125M, seed 0, 75% tile budget)

{chr(10).join(table)}

The first five alternatives were frozen together. After observing the inexpensive OBS score's development advantage, two combinations were declared in a separate development extension: OBS-based pair/singleton placement and OBS-initialized batch exchange. No new-document result was used for either design or finalist selection. The same selection rule was applied across all seven alternatives: improve both datasets, use at most three times baseline compression-stage time, and minimize mean log-PPL.

## Fresh-document confirmation

{chr(10).join(fresh)}

Table PPLs are geometric means over the two fixed calibration pipelines. Intervals resample paired documents after averaging NLL differences over those pipelines; 20,000 bootstrap draws, seed 242083. Two budgets use two-sided 97.5% intervals for a Bonferroni family-wise 95% target. This does not estimate a population distribution of calibration seeds.

{chr(10).join(notes)}

The new 64 documents exclude {launch['confirmation']['excluded_known_document_ids']} known project document IDs and exact text hashes, including the previous LS-selection confirmation set. This is not a semantic-near-duplicate or pretraining-contamination audit.

## OPT-350M transfer (one fixed seed, exploratory)

At a 90% decoder tile budget, fresh C4 PPL changes from {transfer_summary['baseline_ppl']:.5f} to {transfer_summary['candidate_ppl']:.5f}: ratio {transfer_summary['ratio']:.6f}, exploratory paired 95% interval [{tci[0]:.6f}, {tci[1]:.6f}]. Compression-stage times are {tb['compression_seconds']:.2f} and {tc['compression_seconds']:.2f} seconds. Both use {transfer_summary['tiles']} decoder linear tiles and {transfer_summary['full_static_linear_tiles']} including unchanged linear layers. This is one pipeline, a different budget and a different OPT architecture; it does not establish a scaling law.

![Quality and preprocessing cost](figures/cheap_selection/comparison.png)

## What changed and what did not

Inverse-diagonal OBS saliency estimates how hard a weight is to remove after the other inputs compensate: `w_j^2 / [(H + lambda I)^-1]_jj`. Its single-deletion interpretation is exact for the anchored quadratic; applying independent scores to many simultaneous deletions is a proxy. The finalist first fits the OBS-selected support with LS, then uses the compensated residual to propose all favorable pair exchanges simultaneously. It performs a second full-row LS fit and reverts any row whose anchored objective is worse. There are two support fits, rather than dozens of serial exact support exchanges per row. Neither the proposal nor the resulting support is a global optimum.

The conditional-group candidate also spends the existing pair budget on different RIA pairs. That is a matched-resource comparison, not a fixed-group survivor-only ablation. The OBS and batch candidates retain the original basis; all original-basis alternatives use the same layer counts, weight slots and declared selector/map/flag storage. Physical placement, routing, switching power and inference latency were not rerun. The pair add/sub candidate explicitly executes its activation transform and has additional operation/flag costs.

Times begin from cached calibration moments and RIA pairs. They exclude the original common calibration/group preparation and are single-run stage timings, not repeated latency benchmarks. The previous expensive-search timings are historical measurements on the same local GPU. The reference evaluations emulate sparse arithmetic with dense matrix operations and do not measure inference acceleration.

This result is useful algorithm selection and preprocessing progress. **It does not establish a new pruning algorithm.** OBS, SparseGPT, CBS, hard-thresholding/refitting, and structured OBS are prior art; transform-before-pruning also has direct prior art. No matched-quality channel-pruning superiority, +10% dense quality gate, downstream-task improvement or publication readiness follows from this experiment alone.

In fact, the 75% finalist's development WikiText PPL is {selected['validation']['ppl']:.5f}, versus the previously measured dense reference 28.802830: approximately {100*(selected['validation']['ppl']/28.802830-1):.2f}% worse. Thus the +10% gate still **fails on WikiText**, even though the new method improves over both CC baselines. See the [prior dense reference](COMPACTION_FOLLOWUP_REPORT.md). The useful decision is to retain the cheaper OBS-initialized batch method as an improved CC baseline; the expensive exact search and new input-basis proposal are not the recommended default from this screen.

## Validation and reproducibility

Five targeted tests passed: independent rectangular-LS monotonicity/feasibility for batch proposals; orthogonal-transform and explicit-forward equivalence; the pinned SparseGPT contiguous 1:2 special-case match plus mixed-group feasibility; the diagonal-covariance conditional-group oracle; and an independent rectangular-LS check that inverse-diagonal saliency equals the exact single-deletion anchored cost. All completed sources, data and endpoints are hashed, all per-document NLLs reproduce recorded PPL, and declared counts match.

[Original screen protocol](CHEAP_SELECTION_PROTOCOL.md) | [Adaptive development extension](CONDITIONAL_PACKING_EXTENSION.md) | [Frozen finalist](cheap_finalist_launch.json) | [Statistics and audit](results/cheap_selection_summary.json) | [Novelty audit](literature/cheap_selection_novelty.md) | [Screen records](results/cheap_screen.jsonl) | [Extension records](results/conditional_extension.jsonl) | [Fresh results](results/cheap_confirmation.jsonl) | [Transfer results](results/cheap_transfer.jsonl)
'''
(ROOT/'validation/CHEAP_SELECTION_REPORT.md').write_text(report,encoding='utf8')
cn=['# Proposal C: Complete results for cheaper compensation-aware selection','',f"""The selected method is **{labels[launch['finalist']]}** (`{launch['finalist']}`). We completed full-model evaluations of 7 candidates, then checked the finalist at two budgets, with two fixed calibration seeds and fresh documents. We also ran a single-seed transfer check on OPT-350M.""",'',
    'The main idea is to estimate whether other inputs can compensate for a removed input, rather than relying only on its weight and activation magnitude. A cheap second-order score selects the initial inputs, followed by one LS fit. Potentially beneficial selection changes are then applied together, followed by a second LS fit. Any output row whose error increases reverts to the first fit.','',
    '| 125M tile budget | Fresh-document PPL reduction relative to the original score + LS | Processing time: this method / previous expensive search |','|---|---:|---:|']
for c in comparisons:
    s=c['mean_compression_seconds'];ci=c['candidate_baseline_ci97_5']
    cn.append(f"""| {c['rho']:.1%} | {100*(1-c['candidate_baseline_ratio']):.2f}% (interval {100*(1-ci[1]):.2f}%-{100*(1-ci[0]):.2f}%) | {s[launch['finalist']]:.1f} seconds / {s['select_ls']:.1f} seconds |""")
cn+=['',f"""Supplementary check at the 350M, 90% budget: fresh-document PPL {tb['confirmation']['ppl']:.3f} to {tc['confirmation']['ppl']:.3f}. This uses only one calibration seed and provides preliminary transfer evidence.""",'',
    'All development results are retained, including the unsuccessful sum-and-difference input transform, batched selection swaps, and SparseGPT-style selection. The finalist was frozen before the new evaluation. Statistical criteria across the two budgets: '+('all passed' if summary['all_primary_budgets_positive'] else 'not all passed')+'; predefined processing-time and gain-retention targets: '+('all passed' if summary['all_practical_targets_passed'] else 'not all passed')+'.','',
    '**Novelty has not been established.** Second-order scoring and LS both have substantial prior work; these results do not establish a new pruning algorithm. The progress is a more economical implementation than the previous search and the elimination of unsuccessful candidates. This does not automatically establish that CC pays off against channel pruning or meets the evidence requirements for publication.','',
    f"""At the 75% budget, WikiText PPL remains {selected['validation']['ppl']:.3f}, about {100*(selected['validation']['ppl']/28.802830-1):.1f}% worse than the original model at 28.803. The earlier ceiling of +10% therefore remains unmet. See the [original-model record](validation/COMPACTION_FOLLOWUP_REPORT.md).""",'',
    'All runs used the local RTX 3060 Laptop 6 GB; no GPU was rented. The reported time measures model processing starting from cached calibration statistics and groups, not inference acceleration. Previous experiments, documents, and slides are retained.','',
    '[Full report](validation/CHEAP_SELECTION_REPORT.md) | [Results figure](validation/figures/cheap_selection/comparison.pdf) | [Raw statistics](validation/results/cheap_selection_summary.json) | [Novelty review](validation/literature/cheap_selection_novelty.md)']
(ROOT/'ProposalC_Cheap_Selection_Result_zh.md').write_text('\n'.join(cn)+'\n',encoding='utf8')
print(json.dumps(summary,indent=2))
