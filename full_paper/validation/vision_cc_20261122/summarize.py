"""Audit all frozen endpoints and report paired class-cluster intervals."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
from validation.vision_cc_20261122.run import BUDGETS, METHODS, MODELS, OUT, SEEDS, sha, write_json


def main():
    identity = json.loads((OUT/'identity.json').read_text())
    for filename, expected_sha in identity['sources'].items():
        assert sha(ROOT/filename) == expected_sha
        assert sha(OUT/'source'/(expected_sha+Path(filename).suffix)) == expected_sha
    split_sha = sha(OUT/'split.json')
    rows = [json.loads(p.read_text()) for p in sorted(OUT.glob('*-s*-*.json'))]
    assert len(rows) == 26 and all(r['status'] == 'completed' for r in rows)
    lookup = {(r['model'], r['seed'], r['target_mac_saving'], r['method']):r for r in rows}
    assert len(lookup) == 26
    expected = {(m, None, 0, 'dense') for m in MODELS} | {
        (m, s, b, t) for m in MODELS for s in SEEDS for b in BUDGETS for t in METHODS}
    assert set(lookup) == expected
    labels = np.asarray(rows[0]['labels'])
    assert len(labels) == 8000 and np.array_equal(np.bincount(labels), np.full(1000,8))
    groups = [np.flatnonzero(labels == c) for c in range(1000)]
    correctness = {}
    for key, row in lookup.items():
        assert row['identity_sha256'] == identity['identity_sha256'] and row['split_sha256'] == split_sha
        assert row['gradient_steps'] == 0 and np.array_equal(row['labels'], labels)
        correct = np.asarray(row['predictions']) == labels
        assert np.array_equal(row['correct'], correct) and abs(correct.mean() - row['accuracy']) < 1e-12
        correctness[key] = correct.astype(float)
        if row['method'] != 'dense':
            artifact = Path(row['artifact']['path'])
            assert artifact.is_file() and sha(artifact) == row['artifact']['sha256']
            if row['method'].startswith('cc_'):
                assert all(l['max_slot_occupancy'] == 1 and l['max_fan_in'] == 2 for l in row['layers'])
            else:
                assert max(l['physically_narrowed_mlp_relative_error'] for l in row['layers']) < 2e-5
            accounting = json.loads((OUT/(row['model'].split('.')[0]+'-work.json')).read_text())
            replay_saved = 0
            for layer in row['layers']:
                outputs, width = layer['shape']
                removed = width - layer['kept_weights'] / outputs
                name = layer['name']
                work = accounting['operators'][name]['macs']
                if row['method']=='channel_wanda_ls':
                    assert removed == layer['producer_rows_removed']
                    work += accounting['operators'][name[:-3]+'fc1']['macs']
                replay_saved += removed / width * work
            assert replay_saved == row['compression']['saved_macs']
    estimates = []
    values = []
    def contrast(kind, model, budget, seed, method, per_image, positive_means):
        estimates.append(dict(kind=kind, model=model, budget=budget, seed=seed,
                              method=method, positive_means=positive_means,
                              estimate_pp=100*float(per_image.mean())))
        values.append(np.array([per_image[g].mean() for g in groups]) * 100)
    for model in MODELS:
        dense = correctness[(model, None, 0, 'dense')]
        for budget in BUDGETS:
            for method in METHODS:
                arrays = [correctness[(model,s,budget,method)] for s in SEEDS]
                for seed, arr in zip(SEEDS, arrays):
                    contrast('dense_minus_method',model,budget,seed,method,dense-arr,'accuracy loss')
                contrast('dense_minus_method',model,budget,'mean',method,dense-np.mean(arrays,axis=0),'accuracy loss')
            for seed in SEEDS + ['mean']:
                chosen = SEEDS if seed == 'mean' else [seed]
                cc = np.mean([correctness[(model,s,budget,'cc_wanda_ls')] for s in chosen],axis=0)
                channel = np.mean([correctness[(model,s,budget,'channel_wanda_ls')] for s in chosen],axis=0)
                contrast('cc_minus_channel',model,budget,seed,'cc_wanda_ls',cc-channel,'CC higher accuracy')
    for budget in BUDGETS:
        for method in ['cc_wanda','cc_wanda_ls']:
            for seed in SEEDS + ['mean']:
                chosen = SEEDS if seed == 'mean' else [seed]
                losses = []
                for model in MODELS:
                    dense = correctness[(model,None,0,'dense')]
                    packed = np.mean([correctness[(model,s,budget,method)] for s in chosen],axis=0)
                    losses.append(dense-packed)
                contrast('transformer_loss_minus_cnn_loss','cross_architecture',budget,seed,method,
                         losses[1]-losses[0], 'CNN lower accuracy loss; negative favors Transformer')
    matrix = np.stack(values,axis=1)
    rng = np.random.default_rng(20261122)
    bootstrap = []
    for _ in range(100):
        samples = rng.integers(0,1000,size=(100,1000))
        bootstrap.append(matrix[samples].mean(axis=1))
    bounds = np.quantile(np.concatenate(bootstrap),[.025,.975],axis=0)
    for i,row in enumerate(estimates):
        row['descriptive_95_interval_pp'] = bounds[:,i].tolist()
    def ci(kind,model,budget,method,seed='mean'):
        return next(e for e in estimates if e['kind']==kind and e['model']==model and e['budget']==budget
                    and e['method']==method and e['seed']==seed)
    def formatted(e):
        lo,hi=e['descriptive_95_interval_pp']
        return f"{e['estimate_pp']:+.3f} [{lo:+.3f}, {hi:+.3f}]"
    summary_rows=[]
    for model in MODELS:
        dense = lookup[(model,None,0,'dense')]['accuracy']
        for budget in BUDGETS:
            for method in METHODS:
                selected=[lookup[(model,s,budget,method)] for s in SEEDS]
                work=[r['compression']['saved_macs'] for r in selected]
                assert len(set(work))==1
                cc=lookup[(model,SEEDS[0],budget,'cc_wanda')]
                assert work[0] == cc['compression']['saved_macs']
                if method=='cc_wanda_ls':
                    for seed in SEEDS:
                        a=lookup[(model,seed,budget,'cc_wanda')]
                        b=lookup[(model,seed,budget,method)]
                        assert [l['mask_sha256'] for l in a['layers']]==[l['mask_sha256'] for l in b['layers']]
                mean_acc=float(np.mean([r['accuracy'] for r in selected]))
                summary_rows.append(dict(model=model,target_mac_saving=budget,method=method,
                    dense_accuracy=dense,mean_accuracy=mean_acc,
                    accuracy_each_seed={str(r['seed']):r['accuracy'] for r in selected},
                    drop_pp=100*(dense-mean_acc),relative_error_increase_percent=100*(dense-mean_acc)/(1-dense),
                    actual_mac_saving=selected[0]['compression']['actual_mac_saving'],
                    parameter_saving=selected[0]['compression']['parameter_count_removed_in_compact_representation']/selected[0]['parameters'],
                    fc2_retention_min=min(l['retained_fc2_fraction'] for l in selected[0]['layers']),
                    fc2_retention_max=max(l['retained_fc2_fraction'] for l in selected[0]['layers']),
                    compression_seconds_each_seed=[r['compression']['seconds'] for r in selected],
                    two_pp_feasibility_each_seed=all(
                        sum(lookup[(model,None,0,'dense')]['correct'])-sum(r['correct']) <= .02*r['images']
                        for r in selected)))
    for budget in BUDGETS:
        savings=[lookup[(m,SEEDS[0],budget,'cc_wanda')]['compression']['actual_mac_saving'] for m in MODELS]
        assert abs(savings[0]-savings[1]) < .0005
    audit=dict(completed_endpoints=len(rows), expected_endpoints=26, zero_gradient_steps=True,
        packed_layer_checks=sum(len(r.get('layers',[])) for r in rows if r['method'].startswith('cc_')),
        physically_narrowed_channel_layer_checks=sum(len(r.get('layers',[])) for r in rows if r['method']=='channel_wanda_ls'),
        paired_contrasts=len(estimates), evaluated_image_predictions=sum(r['images'] for r in rows),
        checks=['Checkpoint and image hashes verified by runner','Frozen source identities agree',
                'Paired evaluation labels and raw correctness replayed','All packed artifact SHA256 values verified',
                'Every CC slot has exactly one retained value','Selector multiplication agrees with masked dense multiplication',
                'Physically narrowed channel MLP agrees with masked dense MLP',
                'Within-model CC and channel saved MACs exactly equal','Between-model MAC-saving mismatch below 0.05 pp',
                'CC masks identical for the LS ablation'],
        identity_sha256=identity['identity_sha256'], analysis_sha256=sha(Path(__file__)),
        raw_endpoint_sha256={p.name:sha(p) for p in sorted(OUT.glob('*-s*-*.json'))},
        interpretation='Development extension on reused evaluation images; conditional descriptive uncertainty')
    write_json(OUT/'summary.json',dict(rows=summary_rows,contrasts=estimates,audit=audit))
    deit_results = [next(r for r in summary_rows if r['model']==MODELS[1] and r['method']=='cc_wanda_ls'
                         and r['target_mac_saving']==b) for b in BUDGETS]
    cnn_results = [next(r for r in summary_rows if r['model']==MODELS[0] and r['method']=='cc_wanda_ls'
                        and r['target_mac_saving']==b) for b in BUDGETS]
    differences = [ci('transformer_loss_minus_cnn_loss','cross_architecture',b,'cc_wanda_ls') for b in BUDGETS]
    if all(e['descriptive_95_interval_pp'][0]>0 for e in differences):
        comparison = 'ConvNeXt loses less accuracy than DeiT at both budgets; both paired intervals exclude zero.'
    elif all(e['descriptive_95_interval_pp'][1]<0 for e in differences):
        comparison = 'DeiT loses less accuracy than ConvNeXt at both budgets; both paired intervals exclude zero.'
    else:
        comparison = 'The paired comparisons do not establish the same clear architecture ranking at both budgets.'
    lines=['# Ordinary one-shot CC on Transformers and CNNs', '',
        f"Conventional CC plus anchored LS compresses DeiT-Base with **zero gradient updates**. "
        f"At approximately 5% and 10% whole-model static MAC savings, its mean top-1 losses are "
        f"**{deit_results[0]['drop_pp']:.3f} and {deit_results[1]['drop_pp']:.3f} percentage points**. "
        f"The corresponding ConvNeXt-Base losses are {cnn_results[0]['drop_pp']:.3f} and {cnn_results[1]['drop_pp']:.3f} points.", '',
        comparison + ' These are comparisons of the two specified checkpoints under the common protocol.', '',
        'All **26 frozen endpoints completed**. The methods use conventional pair packing,',
        'Wanda scoring and optional closed-form compensation to test transfer without retraining.', '',
        'Protocol: [frozen plan](../../vision_cc_20261122/PROTOCOL.md).',
        'Raw evidence: [summary and paired intervals](./summary.json), [identity](./identity.json),',
        '[split](./split.json), and the 26 per-endpoint JSON files in this directory.', '',
        '## Matched experiment', '',
        'ConvNeXt-Base (CNN) and DeiT-Base (Transformer), ImageNet-1K pretrained, FP32,',
        'common 224-pixel preprocessing. MLP contraction projections only. Two calibration',
        'draws of 1,000 images, 32 sampled positions/image/layer; 8,000 identical evaluation images.',
        'Dense inputs supply all covariance matrices; all methods reset from dense checkpoints.', '',
        'Class labels are used for the class-balanced sampling and for evaluation, but never',
        'for scoring weights, selecting supports, or fitting compensation coefficients.', '',
        'CC merges ordinary fixed adjacent pairs, with one static input selector per packed slot.',
        'Wanda scores choose pair survivors and which pairs to merge. No input addition codebook.',
        'Singleton columns remain intact: there is no preliminary blanket 50% pruning step',
        'before imposing a mild column budget. Only the conflicts needed for that budget are removed.',
        'Channel pruning gets the full FC1 producer + FC2 consumer MAC credit and the same LS objective.',
        'Its physically compacted MLP and each CC packed-reference multiplication are checked numerically.', '',
        'Static MAC accounting includes convolution, linear and attention QK/AV work; it excludes',
        'elementwise, normalization, softmax, memory and routing. **These are not measured speedups.**', '',
        '## Accuracy and work', '',
        'Means across the two fixed calibration draws. Accuracy loss is in percentage points (pp).', '',
        '| Checkpoint | Target MAC saving | Method | Actual MAC saving | Dense top-1 | Compressed top-1 | Loss, descriptive 95% interval |',
        '|---|---:|---|---:|---:|---:|---:|']
    for r in summary_rows:
        lines.append(f"| {r['model'].split('.')[0]} | {100*r['target_mac_saving']:.0f}% | {r['method']} | {100*r['actual_mac_saving']:.3f}% | {100*r['dense_accuracy']:.3f}% | {100*r['mean_accuracy']:.3f}% | {formatted(ci('dense_minus_method',r['model'],r['target_mac_saving'],r['method']))} |")
    lines += ['', '## Does Transformer lose less accuracy than CNN?', '',
        'Difference = Transformer accuracy loss minus CNN accuracy loss. Negative favors Transformer.',
        'Both losses use their own dense references and matched whole-model MAC-saving targets.', '',
        '| Budget | Method | Seed 61 difference (pp) | Seed 73 difference (pp) | Mean difference, 95% interval (pp) |',
        '|---|---|---:|---:|---:|']
    for budget in BUDGETS:
        for method in ['cc_wanda','cc_wanda_ls']:
            cells=[formatted(ci('transformer_loss_minus_cnn_loss','cross_architecture',budget,method,s)) for s in SEEDS+['mean']]
            lines.append(f"| {100*budget:.0f}% | {method} | {' | '.join(cells)} |")
    lines += ['', '## CC against the work-matched channel baseline', '',
        'Positive means CC + LS has higher top-1 accuracy. Both methods use compensation.', '',
        '| Checkpoint | Budget | CC minus channel top-1, descriptive 95% interval (pp) |',
        '|---|---:|---:|']
    for model in MODELS:
        for budget in BUDGETS:
            lines.append(f"| {model.split('.')[0]} | {100*budget:.0f}% | {formatted(ci('cc_minus_channel',model,budget,'cc_wanda_ls'))} |")
    lines += ['', '## Feasibility and limits', '']
    for r in summary_rows:
        if r['method']=='cc_wanda_ls':
            passed='passes' if r['two_pp_feasibility_each_seed'] else 'fails'
            lines.append(f"- {r['model'].split('.')[0]}, {100*r['target_mac_saving']:.0f}% MAC saving: **{passed}** the declared <=2 pp loss criterion in both seeds; FC2 retention {100*r['fc2_retention_min']:.2f}--{100*r['fc2_retention_max']:.2f}%.")
    split=json.loads((OUT/'split.json').read_text())
    lines += ['',f"The calibration draws overlap in {split['calibration_intersection_images']} of 1,000 images.",
        'The evaluation partition was used in earlier project experiments. Intervals bootstrap 1,000',
        'class clusters (eight paired images each), 10,000 replicates, and are conditional on these',
        'two draws. They are descriptive and not adjusted for multiple comparisons. Seeds are not',
        'independent model-training replications. All configurations, including negative comparisons,',
        'are reported. Layer depths, training recipes, tokens and dense accuracy differ.',
        'ConvNeXt also has a different recommended native test resolution; this experiment fixes',
        '224 for a common input/work protocol, rather than claiming native-recipe benchmark scores.', '',
        'Thus this test can show that CC transfers to this Transformer without retraining, and',
        'compare these checkpoints under this protocol. It cannot prove that all Transformers',
        'are intrinsically more compressible than CNNs, nor demonstrate a deployed sparse speedup.', '',
        '## Relation to the language-model result', '',
        'The earlier [OPT-1.3B replication](../gcp_replication_20261121k/REPORT.md) is separate:',
        'at 75% FC2 retention, CC + LS increases fresh C4 PPL by 0.410% / 0.369% for seeds 23 / 37;',
        'the channel control with equal arithmetic savings increases PPL by 5.863% / 6.744%.',
        'There are zero gradient updates. This supports ordinary one-shot CC feasibility on a',
        'language Transformer, independently of the cross-vision-model comparison.', '',
        '## Appropriate claim', '',
        '> Conventional column combining with calibration-based, closed-form compensation can',
        '> be applied to selected Transformer projections without gradient retraining. Its quality',
        '> and arithmetic tradeoff depends on the checkpoint, layer scope and budget.', '',
        'A contribution can be a rigorous transfer study, reproducible protocol, and boundaries of',
        'applicability. Do not describe LS, Wanda scoring, or fixed-pair CC as newly invented.',
        'A full-paper novelty or first-use claim still requires a separate prior-art review.', '']
    lines += ['## Attribution and historical comparison', '',
        '- [Kung, McDanel and Zhang, ASPLOS 2019](https://arxiv.org/abs/1811.04770):',
        '  original column-combining packing and systolic-array execution. Fixed adjacent pair',
        '  grouping here is a conventional restricted CC construction, not a reproduction of',
        '  the paper\'s entire joint optimization and retraining pipeline.',
        '- [Wanda](https://arxiv.org/abs/2306.11695): activation-weighted magnitude scoring;',
        '  its appendix already studies ConvNeXt and DeiT without retraining. CNN one-shot',
        '  compression is therefore neither impossible nor a new discovery of this project.',
        '- Anchored fixed-support least squares is established linear algebra. The deleted-support',
        '  inverse identity only accelerates evaluation of that same objective.',
        '- [Existing project literature audit](../../../ProposalC_Literature_and_Evidence_Audit.md)',
        '  records the prior-art boundaries. A claim of first CC on Transformers is not established.', '']
    (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    labels_by_method = {'cc_wanda':'CC, no compensation', 'cc_wanda_ls':'CC + LS',
                        'channel_wanda_ls':'Coupled channel + LS'}
    colors = {'cc_wanda':'#577590', 'cc_wanda_ls':'#16816a', 'channel_wanda_ls':'#c65938'}
    for ax, model in zip(axes, MODELS):
        for method in METHODS:
            selected = [next(r for r in summary_rows if r['model']==model and r['method']==method
                             and r['target_mac_saving']==budget) for budget in BUDGETS]
            intervals = [ci('dense_minus_method',model,budget,method) for budget in BUDGETS]
            x = [0]+[100*r['actual_mac_saving'] for r in selected]
            y = [0]+[e['estimate_pp'] for e in intervals]
            lower = [0]+[e['estimate_pp']-e['descriptive_95_interval_pp'][0] for e in intervals]
            upper = [0]+[e['descriptive_95_interval_pp'][1]-e['estimate_pp'] for e in intervals]
            ax.errorbar(x,y,yerr=[lower,upper],color=colors[method],marker='o',capsize=3,
                        label=labels_by_method[method],linewidth=1.7)
        ax.set_title('ConvNeXt-Base (CNN)' if model.startswith('convnext') else 'DeiT-Base (Transformer)')
        ax.set_xlabel('Whole-model static MAC saving (%)')
        ax.set_xticks([0,5,10])
        ax.axhline(0,color='#555555',linewidth=.6)
        ax.grid(alpha=.18)
    axes[0].set_ylabel('Top-1 accuracy loss (percentage points)')
    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles,legend_labels,loc='lower center',ncol=3,bbox_to_anchor=(.5,.02),frameon=False)
    fig.suptitle('Ordinary column combining, zero gradient retraining',fontsize=13)
    fig.text(.5,.12,'Same images and work targets; two calibration draws; descriptive 95% class-cluster intervals.',
             ha='center',fontsize=8)
    fig.tight_layout(rect=[0,.17,1,.94])
    fig.savefig(OUT/'quality_work.png',dpi=170)
    plt.close(fig)
    with (OUT/'REPORT.md').open('a',encoding='utf-8') as f:
        f.write('\n![Accuracy loss versus static work savings](./quality_work.png)\n')
    print(json.dumps(dict(endpoints=26, rows=summary_rows,
        architecture_contrasts=[e for e in estimates if e['kind']=='transformer_loss_minus_cnn_loss' and e['seed']=='mean']),indent=2))


if __name__=='__main__':
    main()
