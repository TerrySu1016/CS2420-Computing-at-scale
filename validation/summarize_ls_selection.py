"""Audit every frozen arm, paired fresh-document inference and scientific plots."""
import hashlib,json,math
from datetime import datetime
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    launch_path=ROOT/'validation/ls_selection_launch.json';launch=json.loads(launch_path.read_text())
    ledger=ROOT/'validation/results/ls_selection.jsonl'
    all_rows=[json.loads(line) for line in ledger.read_text().splitlines()]
    rows={json.dumps(r['config'],sort_keys=True):r for r in all_rows if r['status']=='completed'}
    assert set(rows)=={json.dumps(c,sort_keys=True) for c in launch['plans']},'Incomplete frozen comparison'
    for row in rows.values():
        assert row['launch_sha256']==sha(launch_path)
        assert row['confirmation_sha256']==launch['confirmation']['token_sha256']
        assert datetime.fromisoformat(row['started_utc'])>datetime.fromisoformat(launch['created_utc'])
        assert row['no_gradient_retraining']
        assert sha(ROOT/row['endpoint_path'])==row['endpoint_sha256']
        for name in ['validation','development_c4','confirmation']:
            result=row[name];values=np.array(result['window_nll'])
            assert np.isfinite(values).all() and math.isclose(math.exp(values.mean()),result['ppl'],rel_tol=1e-10)
        assert len(row['confirmation']['window_nll'])==64
        assert row['confirmation']['scored_tokens']==64*2047
    for name,value in launch['source_sha256'].items():assert sha(ROOT/name)==value,name
    def get(method,rho,seed):return rows[json.dumps(dict(method=method,rho=rho,seed=seed),sort_keys=True)]
    rng=np.random.default_rng(242073);draws=rng.integers(0,64,size=(20000,64))
    comparisons=[]
    for rho in [.875,.75]:
        before=[get('score_ls',rho,s) for s in [0,1]]
        after=[get('select_ls',rho,s) for s in [0,1]]
        for a,b in zip(before,after):
            for field in ['tiles','value_bits','selector_bits','map_bits','group_size_flag_bits']:
                assert a['hardware'][field]==b['hardware'][field],field
            assert a['calibration_sha256']==b['calibration_sha256']
            assert len(a['layers'])==len(b['layers'])
            for x,y in zip(a['layers'],b['layers']):
                assert x['key']==y['key'] and x['groups']==y['groups']
                assert x['initial_mask_sha256']==y['initial_mask_sha256']
                assert x['mask_sha256']==x['initial_mask_sha256']
                assert y['search']['anchored_objective_after']<=y['search']['anchored_objective_before']*1.00001
        delta=np.array([np.array(b['confirmation']['window_nll'])-np.array(a['confirmation']['window_nll']) for a,b in zip(before,after)])
        avg=delta.mean(0);distribution=avg[draws].mean(1)
        lo,hi=np.exp(np.quantile(distribution,[.0125,.9875]))
        per_seed=np.exp(delta.mean(1))
        reconstruction=[];anchored=[];changed=attempted=rollbacks=0
        for a,b in zip(before,after):
            reconstruction.append(sum(x['calibration_reconstruction'] for x in b['layers'])/sum(x['calibration_reconstruction'] for x in a['layers']))
            anchored.append(sum(x['anchored_objective_fp16'] for x in b['layers'])/sum(x['anchored_objective_fp16'] for x in a['layers']))
            for layer in b['layers']:
                audit=layer['search'];changed+=audit['changed_choices'];attempted+=audit['attempted_swaps'];rollbacks+=audit['numerical_rollback_rows']
        comparisons.append({'rho':rho,'decoder_tiles':before[0]['hardware']['tiles'],
            'full_static_linear_tiles':before[0]['hardware']['tiles']+2358,
            'fresh_ppl_ratio':float(np.exp(avg.mean())),'fresh_ratio_ci97_5':[float(lo),float(hi)],
            'per_seed_fresh_ppl_ratio':per_seed.tolist(),'positive':bool(hi<1 and np.all(per_seed<1)),
            'per_seed_reconstruction_ratio':reconstruction,'per_seed_anchored_ratio':anchored,
            'changed_choices_both_seeds':changed,'attempted_swaps_both_seeds':attempted,
            'numerical_rollback_rows':rollbacks,
            'mean_baseline_compression_seconds':float(np.mean([x['compression_seconds'] for x in before])),
            'mean_search_compression_seconds':float(np.mean([x['compression_seconds'] for x in after])),
            'peak_MiB':max(x['peak_MiB'] for x in before+after),
            'per_seed_validation_ppl_ratio':[b['validation']['ppl']/a['validation']['ppl'] for a,b in zip(before,after)],
            'per_seed_development_c4_ppl_ratio':[b['development_c4']['ppl']/a['development_c4']['ppl'] for a,b in zip(before,after)]})
    summary={'complete':True,'launch_sha256':sha(launch_path),'ledger_sha256':sha(ledger),
        'all_8_completed':len(rows)==8,'positive_budgets':[c['rho'] for c in comparisons if c['positive']],
        'comparisons':comparisons,'no_gradient_retraining':True,
        'failed_attempts':[r for r in all_rows if r['status']!='completed'],
        'inference_scope':'20,000 paired document bootstrap resamples, NLL averaged over two fixed calibration seeds. 97.5% per-budget intervals for two prespecified budgets. Conditional evidence, not future-seed or model-family coverage.',
        'analysis_source_sha256':sha(Path(__file__))}
    (ROOT/'validation/results/ls_selection_summary.json').write_text(json.dumps(summary,indent=2))
    plot=ROOT/'validation/figures/ls_selection';plot.mkdir(exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10.5,4.2),layout='constrained')
    for j,c in enumerate(comparisons):
        ratio=c['fresh_ppl_ratio'];lo,hi=c['fresh_ratio_ci97_5']
        axes[0].errorbar([j],[100*(ratio-1)],yerr=[[100*(ratio-lo)],[100*(hi-ratio)]],fmt='o',capsize=6,color='#146c94')
        axes[0].scatter([j-.06,j+.06],100*(np.array(c['per_seed_fresh_ppl_ratio'])-1),s=22,color='#ef8b2c',label='Individual calibration seeds' if j==0 else None)
    axes[0].axhline(0,color='gray',linestyle='--',linewidth=1)
    axes[0].set_xticks([0,1],['87.5%','75%']);axes[0].set_ylabel('Fresh C4 PPL change vs score + LS (%)')
    axes[0].set_xlabel('Decoder linear tile-work budget');axes[0].set_title('Whole-model quality; lower is better')
    axes[0].legend(fontsize=8)
    x=np.arange(2)
    axes[1].bar(x-.18,[c['mean_baseline_compression_seconds']/60 for c in comparisons],.36,label='Score + LS',color='#bccbd2')
    axes[1].bar(x+.18,[c['mean_search_compression_seconds']/60 for c in comparisons],.36,label='LS-aware selection + LS',color='#146c94')
    axes[1].set_xticks(x,['87.5%','75%']);axes[1].set_ylabel('Offline compression time (minutes)')
    axes[1].set_title('Cost of choosing better survivors');axes[1].legend(fontsize=8)
    fig.suptitle('OPT-125M | fixed groups and weight budget | no gradient recovery\n64 new C4 documents; paired 97.5% intervals, conditional on two seeds',fontsize=11)
    for ext in ['png','pdf']:fig.savefig(plot/f'comparison.{ext}',dpi=170)
    plt.close(fig)
    lines=['# LS-aware CC survivor selection: completed experiment','',
        'All eight frozen full-model configurations completed. The comparison changes only the within-pair survivor choice; groups, layer budgets, calibration tensors, LS damping and deployment precision are matched. No gradient recovery is performed.','',
        'The bounded search tests at most 64 pair exchanges per output row, once. Each candidate is judged by the exact whole-row anchored LS optimum with other group choices fixed. A cheap shortlist makes this a heuristic, not a global support optimizer.','',
        '| Decoder tile budget | Seed | Method | WT validation PPL | Existing C4 PPL | New C4 PPL | Offline seconds |',
        '|---|---:|---|---:|---:|---:|---:|']
    for rho in [.875,.75]:
        for seed in [0,1]:
            for method in ['score_ls','select_ls']:
                r=get(method,rho,seed)
                lines.append(f"| {rho:.1%} | {seed} | {method} | {r['validation']['ppl']:.5f} | {r['development_c4']['ppl']:.5f} | {r['confirmation']['ppl']:.5f} | {r['compression_seconds']:.2f} |")
    lines+=['','| Budget | New C4 PPL ratio | Paired 97.5% interval | Seed ratios | Prespecified positive criterion |',
            '|---|---:|---|---|---|']
    for c in comparisons:
        interval='['+', '.join(f'{v:.6f}' for v in c['fresh_ratio_ci97_5'])+']'
        seed_ratios=', '.join(f'{v:.6f}' for v in c['per_seed_fresh_ppl_ratio'])
        lines.append(f"| {c['rho']:.1%} | {c['fresh_ppl_ratio']:.6f} | {interval} | {seed_ratios} | {c['positive']} |")
    lines+=['','Ratios below 1 favor LS-aware selection. Two prespecified budgets use Bonferroni-adjusted intervals; bootstrap samples are paired documents, not repeated seed outcomes treated as independent documents.','',
        '![Paired quality and offline cost](figures/ls_selection/comparison.png)','',
        '## Numerical and deployment audit','',
        'Independent augmented rectangular LS tests verified the swap loss and inverse update. A tiny exhaustive oracle checks a correlated-feature example where the original higher-magnitude survivor is inferior after compensation. Final real-model coefficients use the unchanged exact fixed-support LS solver.','']
    for c in comparisons:
        lines.append(f"- Budget {c['rho']:.1%}: calibration reconstruction ratios by seed {c['per_seed_reconstruction_ratio']}; changed pair choices across both seeds {c['changed_choices_both_seeds']:,}; numerical row rollbacks {c['numerical_rollback_rows']}; peak allocation {c['peak_MiB']:.1f} MiB. Both methods use {c['decoder_tiles']} decoder linear tiles / {c['full_static_linear_tiles']} including the unchanged head.")
    lines+=['','## Interpretation and limits','',
        'A positive result supports compensation-aware survivor selection within this CC representation, with additional offline computation and unchanged static representation cost. Compression timings begin from the cached calibration moments and RIA pairs; their common original preparation cost is excluded. No physical runtime or switching-power improvement is measured. It does not establish a new algorithm: constrained LS, inverse-Hessian pruning, and coordinate exchange are established ideas. A dedicated comparison with group-constrained OBS/SparseGPT-style selection is needed before claiming a method contribution.','',
        'This experiment compares two CC pipelines; it does not establish superiority over fair channel pruning or SliceGPT, a +10% dense-model quality gate, real hardware acceleration, or applicability to other model families. New documents exclude known calibration, recovery and prior evaluation IDs/full-text hashes, not semantic near duplicates or pretraining data. Both calibration seeds were previously used elsewhere; inference is conditional on these fixed pipelines.','',
        '[Protocol](LS_SELECTION_PROTOCOL.md) | [Mathematical note and prior-art boundary](LS_SELECTION_METHOD_NOTE.md) | [Frozen launch](ls_selection_launch.json) | [Raw records](results/ls_selection.jsonl) | [Statistics](results/ls_selection_summary.json) | [Search implementation](../ccpack/ls_selection.py)','']
    (ROOT/'validation/LS_SELECTION_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    if len(summary['positive_budgets'])==2:
        conclusion='Conclusion: both budgets passed the predefined fresh-text comparison, with consistent improvement across both calibration seeds. The improvement must be considered alongside its magnitude and offline processing cost.'
    elif summary['positive_budgets']:
        conclusion='Conclusion: only some budgets passed the predefined fresh-text comparison; the improvement cannot be generalized to all budgets.'
    else:
        conclusion='Conclusion: no budget passed all predefined positive-result criteria. Better local fitting has not yet established a reliable full-model benefit.'
    zh=['# CC: Choosing survivors using post-compensation error','',conclusion,'',
        'Eight full-model experiments are complete: OPT-125M, two tile budgets, two calibration seeds, and two selection methods. Both methods use identical groups, budgets, and LS compensation, with no recovery training.','',
        'The new method tries replacing the retained input within a group, computes the error after refitting the entire output row, and accepts the replacement only if error decreases. It checks at most 64 groups per output row; this is a bounded search, not a global optimum.','',
        '| Retained decoder linear tiles | Relative PPL change on fresh held-out text | Adjusted confidence interval | Both seeds improve and interval passes |',
        '|---|---:|---|---|']
    for c in comparisons:
        lo,hi=c['fresh_ratio_ci97_5']
        zh.append(f"""| {c['rho']:.1%} | {100*(c['fresh_ppl_ratio']-1):+.2f}% | [{100*(lo-1):+.2f}%, {100*(hi-1):+.2f}%] | {'Yes' if c['positive'] else 'No'} |""")
    zh+=['','Negative values mean lower PPL and better quality. The intervals use paired resampling of 64 fresh documents and adjustment for the two budgets. They do not characterize all future seeds or other models.','',
        'This comparison tests whether selection based on post-compensation error improves on scoring followed by compensation. It does not independently establish novelty, superiority to channel pruning at matched cost, satisfaction of all original quality gates, or measured hardware acceleration.','',
        'The cost is slower offline compression; inference uses the same number of weight slots and selectors. No GPU was rented. The times below start from cached calibration statistics and groups and exclude the initial preparation shared by both methods.','']
    for c in comparisons:
        zh.append(f"""- {c['rho']:.1%} budget: the original method averages {c['mean_baseline_compression_seconds']:.0f} seconds, and the new method {c['mean_search_compression_seconds']/60:.1f} minutes.""")
    zh+=['',
        '[Full report](validation/LS_SELECTION_REPORT.md) | [Raw results](validation/results/ls_selection.jsonl) | [Experimental protocol](validation/LS_SELECTION_PROTOCOL.md) | [Figure](validation/figures/ls_selection/comparison.pdf)','']
    (ROOT/'ProposalC_LS_Selection_Result_zh.md').write_text('\n'.join(zh),encoding='utf8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
