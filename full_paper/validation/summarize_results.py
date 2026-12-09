"""Derive report tables and figures from completed append-only experiment records."""
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT/'validation/results'


def read(name):
    path = RESULTS/name
    return [] if not path.exists() else [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def paired_interval(values, labels, repeats=2000, seed=193):
    """Percentile bootstrap within fixed classes, preserving paired outcomes.

    Conditions on the chosen calibration sample, pretrained models and class list.
    It does not estimate variability from retraining or calibration-seed changes.
    """
    values, labels = np.asarray(values, float), np.asarray(labels)
    classes = np.unique(labels)
    grouped = [values[labels == label] for label in classes]
    if len({len(g) for g in grouped}) != 1:
        raise ValueError('This balanced protocol requires equal class counts')
    grouped = np.stack(grouped)
    rng = np.random.default_rng(seed)
    estimates = []
    for start in range(0, repeats, 50):
        count = min(50, repeats-start)
        indices = rng.integers(0, grouped.shape[1], (count, *grouped.shape))
        samples = grouped[np.arange(len(classes))[None,:,None], indices]
        estimates.extend(samples.mean(axis=(1,2)))
    return {'mean_pp': float(values.mean()*100),
            'conditional_95_percentile_interval_pp': (np.quantile(estimates,[.025,.975])*100).tolist(),
            'bootstrap_replicates': repeats, 'bootstrap_seed': seed}


def main():
    ledgers = {name:read(name) for name in ['opt125m_g1.jsonl','opt125m_g2_dev.jsonl',
        'opt125m_unstructured_dev.jsonl','opt125m_slice_dev.jsonl','vision_exploratory.jsonl']}
    for name, records in ledgers.items():
        for r in records:
            if r['status'] != 'completed': continue
            if 'ppl' in r and (not np.isfinite(r['ppl']) or r['ppl'] < 1):
                raise AssertionError(f'Invalid completed perplexity in {name}')
            if 'accuracy' in r and not 0 <= r['accuracy'] <= 1:
                raise AssertionError(f'Invalid completed accuracy in {name}')
    summary = {'generated_utc':datetime.now(timezone.utc).isoformat(),
               'counts':{name:{'completed':sum(r['status']=='completed' for r in rows),
                               'failed':sum(r['status']=='failed' for r in rows)} for name,rows in ledgers.items()}}
    lines = ['# Automatically derived validation tables', '',
             'All language-model development values use WikiText-2 validation; G1 uses its test split. '
             'Seed 0 except the declared light-budget seed check; no language-model confidence intervals.', '',
             '## G1: official test-set reproduction', '',
             '| Method | PPL (FP32 CE) | Paper anchor | Relative difference | Compression s | Peak allocated MiB |',
             '|---|---:|---:|---:|---:|---:|']
    anchors={'dense':27.66,'wanda':38.96,'sparsegpt-original':36.85,'magnitude':193.0}
    g1=[r for r in ledgers['opt125m_g1.jsonl'] if r['status']=='completed']
    summary['g1']=[]
    for r in g1:
        relative=r['ppl']/anchors[r['method']]-1
        summary['g1'].append({'method':r['method'],'ppl':r['ppl'],'anchor':anchors[r['method']],
                              'relative_difference':relative})
        lines.append(f"| {r['method']} | {r['ppl']:.4f} | {anchors[r['method']]:.2f} | {relative:+.3%} | {r['compression_seconds']:.1f} | {r['peak_allocated_MiB']:.0f} |")
    lines.extend(['','## G2: same-split development comparisons','',
                  '| Method | Compensation | Seed | Retained block entries / slots | PPL | Compression s | Peak allocated MiB |',
                  '|---|---|---:|---:|---:|---:|---:|'])
    g2=[r for r in ledgers['opt125m_g2_dev.jsonl'] if r['status']=='completed']
    summary['g2']=[]
    for r in g2:
        c=r['config']; rho=1.0 if c['grouping']=='dense' else c['rho']
        item={'grouping':c['grouping'],'compensation':c['compensation'],'rho':rho,'seed':c['seed'],
              'ppl':r['ppl'],'compression_seconds':r['compression_seconds'],
              'peak_allocated_MiB':r['peak_allocated_MiB']}
        if r['layers']:
            item['realized_entry_ratio']=sum(l['retained_count'] for l in r['layers'])/sum(np.prod(l['shape']) for l in r['layers'])
            if abs(item['realized_entry_ratio']-rho)>1e-10: raise AssertionError('Budget mismatch')
        summary['g2'].append(item)
        lines.append(f"| {c['grouping']} | {c['compensation']} | {c['seed']} | {rho:.3f} | {r['ppl']:.4f} | {r['compression_seconds']:.1f} | {r['peak_allocated_MiB']:.0f} |")
    unstructured=[r for r in ledgers['opt125m_unstructured_dev.jsonl'] if r['status']=='completed']
    for r in unstructured:
        lines.append(f"| {r['method']} (unstructured) | native | {r['config']['seed']} | {1-r['block_weight_sparsity']:.3f} | {r['ppl']:.4f} | {r['compression_seconds']:.1f} | {r['peak_allocated_MiB']:.0f} |")
    summary['unstructured_dev']=[{k:r[k] for k in ['method','ppl','block_weight_sparsity','compression_seconds','peak_allocated_MiB']} for r in unstructured]
    slices=[r for r in ledgers['opt125m_slice_dev.jsonl'] if r['status']=='completed']
    summary['slicegpt']=[{k:r[k] for k in ['ppl','retained_embedding_dimension','parameter_ratio','dense_parameters','sliced_parameters','compression_seconds','peak_allocated_MiB']} for r in slices]
    for r in slices:
        lines.extend(['',f"SliceGPT: residual width 768 → {r['retained_embedding_dimension']}; PPL **{r['ppl']:.4f}**; "
                      f"total parameter ratio **{r['parameter_ratio']:.4f}** ({r['sliced_parameters']:,}/{r['dense_parameters']:,}); "
                      f"compression {r['compression_seconds']:.1f} s; peak allocated {r['peak_allocated_MiB']:.0f} MiB.",
                      'Its residual-width reduction is not the same cost constraint as the grouped slot ratio.'])
    vision=[r for r in ledgers['vision_exploratory.jsonl'] if r['status']=='completed']
    summary['vision']=[]; summary['vision_architecture_contrast']=[]
    if vision:
        lines.extend(['','## Exploratory vision results','',
                      '| Model | Method | Accuracy % | Drop vs own dense, pp | Conditional 95% interval, pp | Peak MiB |',
                      '|---|---|---:|---:|---|---:|'])
        dense={r['model']:r for r in vision if r['method']=='dense'}
        for r in vision:
            base=dense[r['model']]
            if r['labels'] != base['labels']: raise AssertionError('Unpaired image order')
            if abs(np.mean(r['correct'])-r['accuracy'])>1e-12: raise AssertionError('Accuracy mismatch')
            delta=np.asarray(base['correct'],int)-np.asarray(r['correct'],int)
            interval=paired_interval(delta,r['labels'])
            summary['vision'].append({'model':r['model'],'method':r['method'],'accuracy':r['accuracy'],
                                      'drop':interval,'eligible_weight_fraction':r['eligible_weight_fraction'],
                                      'peak_allocated_MiB':r['peak_allocated_MiB']})
            lo,hi=interval['conditional_95_percentile_interval_pp']
            lines.append(f"| {r['model']} | {r['method']} | {r['accuracy']*100:.3f} | {interval['mean_pp']:.3f} | [{lo:.3f}, {hi:.3f}] | {r['peak_allocated_MiB']:.0f} |")
        for model,r in dense.items():
            lines.extend(['',f"Pruning scope, {model}: {r['eligible_module_count']} eligible modules, "
                          f"{r['eligible_weight_fraction']:.3%} of {r['parameters']:,} total parameters. "
                          'Each pruned method removes half of those eligible weights.'])
        cnn='convnext_base.fb_in1k'; vit='deit_base_patch16_224.fb_in1k'
        by={(r['model'],r['method']):r for r in vision}
        if cnn in dense and vit in dense:
            for method in ['magnitude_row50','wanda_row50','cc_fixed_1of2']:
                if (cnn,method) not in by or (vit,method) not in by: continue
                a,b=by[cnn,method],by[vit,method]
                if a['labels']!=b['labels']: raise AssertionError('Cross-model pairing mismatch')
                delta=(np.asarray(dense[vit]['correct'],int)-np.asarray(b['correct'],int)
                       -np.asarray(dense[cnn]['correct'],int)+np.asarray(a['correct'],int))
                interval=paired_interval(delta,a['labels'])
                summary['vision_architecture_contrast'].append({'method':method,**interval})
                lo,hi=interval['conditional_95_percentile_interval_pp']
                lines.extend(['',f"DeiT drop minus ConvNeXt drop, {method}: {interval['mean_pp']:+.3f} pp "
                              f"[{lo:+.3f}, {hi:+.3f}]. Positive means DeiT loses more accuracy in this paired comparison."])
        lines.extend(['','Intervals resample evaluation images within each of the 1,000 fixed classes, preserving pairing. '
                      'They condition on this calibration split and these two checkpoints; they do not measure architecture causality or calibration-seed uncertainty.'])
    completed=[r for rows in ledgers.values() for r in rows if r['status']=='completed']
    summary['resource_totals']={'completed_runs':len(completed),
        'max_peak_allocated_MiB':max((r['peak_allocated_MiB'] for r in completed),default=0),
        'logged_compute_seconds':sum(r.get('compression_seconds',0)+r.get('evaluation_seconds',0)+r.get('calibration_seconds',0)+r.get('pruning_seconds',0) for r in completed),
        'note':'Wall time of logged phases, not summed GPU kernel time; excludes downloads, setup, loading, and failed attempts.'}
    (RESULTS/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    (ROOT/'validation/RESULT_TABLES.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    plot(summary)
    print(json.dumps(summary['counts'])); print(json.dumps(summary['resource_totals']))


def plot(summary):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    figures=ROOT/'validation/figures';figures.mkdir(exist_ok=True)
    rows=summary['g2']
    if rows:
        fig,ax=plt.subplots(figsize=(10,6.5),layout='constrained')
        names=[f"{r['grouping']} / {r['compensation']} / {r['rho']:.3f} / s{r['seed']}" for r in rows]
        ax.scatter([r['ppl'] for r in rows],names,s=55,color=['#495C73' if r['grouping']=='dense' else '#25847B' for r in rows])
        ax.set_xscale('log');ax.invert_yaxis();ax.set_xlabel('Perplexity (log scale; lower is better)')
        ax.set_title('OPT-125M development screening | WikiText-2 validation\nRetained block-slot/entry ratios; s0/s1/s2 are pipeline seeds')
        for i,r in enumerate(rows):ax.text(r['ppl']*1.025,i,f"{r['ppl']:.2f}",va='center',fontsize=9)
        ax.set_xlim(right=max(r['ppl'] for r in rows)*1.45);ax.grid(axis='x',alpha=.15)
        fig.savefig(figures/'opt125m_development.png',dpi=180);fig.savefig(figures/'opt125m_development.pdf');plt.close(fig)
    rows=summary['vision']
    if rows:
        fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
        methods=['magnitude_row50','wanda_row50','cc_fixed_1of2'];x=np.arange(len(methods))
        for j,(name,label,color) in enumerate([('convnext_base.fb_in1k','ConvNeXt-B','#25847B'),('deit_base_patch16_224.fb_in1k','DeiT-B','#B65638')]):
            data={r['method']:r for r in rows if r['model']==name}
            if not all(m in data for m in methods):continue
            y=np.array([data[m]['drop']['mean_pp'] for m in methods]);ci=np.array([data[m]['drop']['conditional_95_percentile_interval_pp'] for m in methods]).T
            ax.bar(x+(j-.5)*.32,y,.32,label=label,color=color,yerr=np.vstack([y-ci[0],ci[1]-y]),capsize=4)
        ax.set_xticks(x,['Magnitude 50%','Wanda 50%','Fixed one-of-two']);ax.set_ylabel('Accuracy drop vs own dense model (percentage points)')
        ax.set_title('Exploratory ImageNet-V2 held-out partition (8,000 images)\nConditional paired 95% intervals; one calibration split');ax.legend();ax.grid(axis='y',alpha=.15)
        fig.savefig(figures/'vision_accuracy_drop.png',dpi=180);fig.savefig(figures/'vision_accuracy_drop.pdf');plt.close(fig)


if __name__=='__main__':main()
