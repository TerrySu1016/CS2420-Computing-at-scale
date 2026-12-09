"""Paired per-example downstream statistics from full saved harness outputs."""
import hashlib,json,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];DIR=ROOT/'validation/results/lmeval'
CONFIGS=[('dense',1.)]+[(m,r) for r in [.875,.75] for m in ['cc_sensitive','graph_sensitive']]

def main():
    manifest=json.loads((ROOT/'validation/lmeval_task_manifest.json').read_text());expected={r['task']:r['documents'] for r in manifest['records']}
    task_manifest_sha=hashlib.sha256((ROOT/'validation/lmeval_task_manifest.json').read_bytes()).hexdigest()
    model_revision=json.loads((ROOT/'validation/assets_manifest.json').read_text())['model_revision']
    records={};digests={}
    for method,rho in CONFIGS:
        p=DIR/f'{method}_rho{rho}_seed0.json';r=json.loads(p.read_text());assert r['status']=='completed'
        assert r['config']=={'recipe':method,'rho':rho} and r['seed']==0
        assert r['task_manifest_sha256']==task_manifest_sha and r['model_revision']==model_revision
        assert r['model_repo']=='facebook/opt-125m' and r['versions']['lm-eval']=='0.4.4'
        for name,sha in r['source_sha256'].items():
            archived=ROOT/'validation/source_snapshots'/(sha+Path(name).suffix)
            assert hashlib.sha256(archived.read_bytes()).hexdigest()==sha
        records[(method,rho)]=r;digests[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    assert all(r['versions']==records[('dense',1.)]['versions'] for r in records.values())
    points=[];comparisons=[];rng=np.random.default_rng(2420405)
    samples={}
    for task,count in expected.items():
        for config,r in records.items():
            ss=sorted(r['result']['samples'][task],key=lambda x:x['doc_id']);assert len(ss)==count
            assert len({x['doc_id'] for x in ss})==count
            samples[(config,task)]=ss
            assert r['result']['n-shot'][task]==0
            for metric in ['acc','acc_norm']:
                values=np.asarray([x[metric] for x in ss],float);assert np.isin(values,[0,1]).all()
                reported=r['result']['results'][task][metric+',none'];assert math.isclose(values.mean(),reported,abs_tol=1e-12)
                points.append({'method':config[0],'rho':config[1],'task':task,'metric':metric,'accuracy':reported,'examples':count})
        dense=samples[(('dense',1.),task)]
        for config in records:
            assert all((x['doc_hash'],x['prompt_hash'],x['target_hash'])==(y['doc_hash'],y['prompt_hash'],y['target_hash']) for x,y in zip(samples[(config,task)],dense))
        pairs=[(('cc_sensitive',r),('graph_sensitive',r)) for r in [.875,.75]]+[(c,('dense',1.)) for c in records if c[0]!='dense']
        for first,second in pairs:
            for metric in ['acc','acc_norm']:
                a=np.array([x[metric] for x in samples[(first,task)]],float);b=np.array([x[metric] for x in samples[(second,task)]],float);delta=a-b
                # Paired accuracy deltas are -1/0/+1. Multinomial resampling
                # of these empirical categories is exactly the distribution
                # of the paired-example bootstrap mean, without huge arrays.
                probabilities=np.bincount((delta+1).astype(int),minlength=3)/count
                draws=rng.multinomial(count,probabilities,size=10000)
                boot=(draws[:,2]-draws[:,0])/count
                ci=np.quantile(boot,[.025,.975])
                comparisons.append({'first':list(first),'second':list(second),'task':task,'metric':metric,
                                    'mean_accuracy_difference':float(delta.mean()),'paired_example_95_ci':ci.tolist(),
                                    'first_only_correct':int(((a==1)&(b==0)).sum()),'second_only_correct':int(((a==0)&(b==1)).sum())})
    summary={'complete':True,'model_configurations':5,'task_evaluations':15,'points':points,'paired_comparisons':comparisons,'raw_sha256':digests,
             'scope':'Full zero-shot tasks; one development calibration seed. 10,000 paired example resamples, conditional on the fixed pipelines. No population-seed or multiple-testing coverage.'}
    failure_path=ROOT/'validation/results/lmeval_failed_attempts.jsonl'
    failures=[json.loads(s) for s in failure_path.read_text(encoding='utf8').splitlines()] if failure_path.exists() else []
    summary.update(task_manifest_sha256=task_manifest_sha,model_revision=model_revision,
                   retained_execution_failures=failures,summary_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (ROOT/'validation/results/lmeval_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Zero-shot downstream results','',summary['scope'],'',
           '| Method | Tile retention | Task | Examples | Accuracy | Normalized accuracy |','|---|---:|---|---:|---:|---:|']
    for config in CONFIGS:
        for task,count in expected.items():
            pp=[p for p in points if (p['method'],p['rho'])==config and p['task']==task];d={p['metric']:p['accuracy'] for p in pp}
            lines.append(f'| {config[0]} | {config[1]:.1%} | {task} | {count} | {d["acc"]:.2%} | {d["acc_norm"]:.2%} |')
    lines+=['','## Paired accuracy differences','',
            'Positive differences favor the first pipeline. Intervals below are percentage points; no hypothesis was chosen after seeing these task outcomes.','',
            '| First | Second | Task | Metric | Difference [95% CI], percentage points |','|---|---|---|---|---:|']
    for x in comparisons:
        lo,hi=x['paired_example_95_ci'];lines.append(f'| {x["first"]} | {x["second"]} | {x["task"]} | {x["metric"]} | {100*x["mean_accuracy_difference"]:.3f} [{100*lo:.3f}, {100*hi:.3f}] |')
    lines+=['','![Paired downstream comparisons](./figures/phase4/downstream_paired.png)','',
            'Model/data revisions, prompts, per-example scores and correctness are preserved in the raw results. See [the frozen protocol](./LMEVAL_PROTOCOL.md) and [machine-readable summary](./results/lmeval_summary.json).','',
            f'{len(failures)} execution failure(s) remain in the separate failure ledger. A failed metadata serialization supplies no model-quality observation and is not another replicate. See [the execution amendment](./LMEVAL_EXECUTION_NOTES.md).','',
            'The model was supplied to the harness as a local instantiated model. Its generic internal revision field says main and the workspace Git field is empty; the outer record instead stores the pinned checkpoint revision and source hashes. No model download or inference revision change occurred.','']
    (ROOT/'validation/LMEVAL_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    plot_pairs(comparisons)
    print('Verified five pipelines, fifteen full task evaluations, and paired prompts/outcomes.')


def plot_pairs(comparisons):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams['pdf.fonttype']=42
    fig,axes=plt.subplots(1,2,figsize=(10,4.5),layout='constrained',sharey=True)
    labels=[]
    for ax,metric in zip(axes,['acc','acc_norm']):
        points=[p for p in comparisons if p['metric']==metric and p['first'][0]=='cc_sensitive' and p['second'][0]=='graph_sensitive']
        points.sort(key=lambda p:(p['task'],-p['first'][1]))
        values=100*np.array([p['mean_accuracy_difference'] for p in points])
        cis=100*np.array([p['paired_example_95_ci'] for p in points])
        labels=[f'{p["task"]} / {p["first"][1]:.1%}' for p in points]
        ax.errorbar(values,np.arange(len(points)),xerr=[values-cis[:,0],cis[:,1]-values],
                    fmt='o',capsize=3,color='#237B75')
        ax.axvline(0,color='grey',ls='--')
        ax.set(title='Accuracy' if metric=='acc' else 'Normalized accuracy',
               xlabel='CC minus channel (percentage points)')
        ax.grid(axis='x',alpha=.15)
        ax.spines[['top','right']].set_visible(False)
    axes[0].set_yticks(np.arange(len(labels)),labels,fontsize=9)
    axes[0].invert_yaxis()
    fig.suptitle('Full zero-shot tasks; paired intervals conditional on seed 0',fontsize=11)
    out=ROOT/'validation/figures/phase4'
    fig.savefig(out/'downstream_paired.png',dpi=180)
    fig.savefig(out/'downstream_paired.pdf')
    plt.close(fig)

if __name__=='__main__':main()
