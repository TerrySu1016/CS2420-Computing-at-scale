"""Recompute accuracies and paired item-bootstrap differences from raw samples."""
import json,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201/downstream'
PAPER=ROOT/'paper/lc_20261201'
METRICS={'piqa':('acc',1838),'arc_easy':('acc_norm',2376)}

def interval(delta):
    # Exactly the item-bootstrap distribution for differences in {-1,0,+1}.
    d=np.asarray(delta);counts=np.array([(d==v).sum() for v in (-1,0,1)])
    draws=np.random.default_rng(24201202).multinomial(len(d),counts/len(d),size=5000)
    return (100*np.quantile((draws[:,2]-draws[:,0])/len(d),[.025,.975])).tolist()

def main():
    results={};records=[];pairs=[];sources={}
    for p in OUT.glob('opt*.json'):
        r=json.loads(p.read_text())
        if r['status']!='completed':continue
        key=(r['model'],r['method'],r['points']);results[key]=r
        sources[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
        row=dict(model=r['model'],method=r['method'],points=r['points'])
        for task,(metric,n) in METRICS.items():
            samples=r['result']['samples'][task];assert len(samples)==n
            assert len({s['doc_id'] for s in samples})==n
            score=float(np.mean([s[metric] for s in samples]));assert abs(score-r['result']['results'][task][metric+',none'])<1e-12
            row[task]=dict(accuracy_pct=100*score,correct=round(score*n),items=n,primary_metric=metric)
        records.append(row)
    if not records:return
    for key,r in results.items():
        if key[1]=='dense':continue
        for baseline in ('dense','cc'):
            base=results.get((key[0],baseline,41))
            if base is None or (key[1]=='cc' and baseline=='cc'):continue
            for task,(metric,n) in METRICS.items():
                a={s['doc_id']:s for s in r['result']['samples'][task]};b={s['doc_id']:s for s in base['result']['samples'][task]}
                assert a.keys()==b.keys()
                assert all(all(a[i][k]==b[i][k] for k in ('doc_hash','prompt_hash','target_hash')) for i in a)
                delta=np.array([a[i][metric]-b[i][metric] for i in sorted(a)])
                pairs.append(dict(model=key[0],method=key[1],points=key[2],baseline=baseline,task=task,
                    difference_pp=float(100*delta.mean()),ci95_pp=interval(delta),improved=int((delta==1).sum()),regressed=int((delta==-1).sum())))
    out=dict(status='completed' if len(records)==8 else 'partial',planned_endpoints=8,completed_endpoints=len(records),
        records=records,paired_comparisons=pairs,source_sha256=sources,
        scope='Full zero-shot tasks, seed 0, 75% block retention; secondary development evidence. Descriptive paired item bootstrap, 5000 resamples, no multiple-testing correction or equivalence claim.')
    (OUT/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    order={'dense':0,'cc':1,'lc':2};lines=[]
    for r in sorted(records,key=lambda r:(r['model'],order[r['method']],-r['points'])):
        name='LC, $c=1$' if r['points']==1 else r['method'].upper()
        lines.append(f"{r['model'].upper()} & {name} & {r['piqa']['accuracy_pct']:.2f} & {r['arc_easy']['accuracy_pct']:.2f} \\\\")
    (PAPER/'table_tasks.tex').write_text('\\begin{tabular}{llrr}\n\\toprule OPT & Format & PIQA & ARC-Easy\\\\\n\\midrule\n'+'\n'.join(lines)+'\n\\bottomrule\n\\end{tabular}\n')
    report=['# Secondary zero-shot task evaluation','',out['scope'],'',f"Completed endpoints: {len(records)}/8.",'',
            '| Model | Format | PIQA accuracy (%) | ARC-Easy normalized accuracy (%) |','|---|---|---:|---:|']
    for r in records:report.append(f"| OPT-{r['model']} | {r['method'].upper()}{' c=1' if r['points']==1 else ''} | {r['piqa']['accuracy_pct']:.3f} | {r['arc_easy']['accuracy_pct']:.3f} |")
    report+=['','## Paired differences','', '| Model | Method | Reference | Task | Difference (pp) | 95% interval (pp) |','|---|---|---|---|---:|---|']
    for r in pairs:report.append(f"| OPT-{r['model']} | {r['method'].upper()}{' c=1' if r['points']==1 else ''} | {r['baseline'].upper()} | {r['task']} | {r['difference_pp']:+.3f} | [{r['ci95_pp'][0]:+.3f}, {r['ci95_pp'][1]:+.3f}] |")
    report+=['','A confidence interval containing zero does not establish equivalence. All completed results are retained, including regressions. Raw scores and item identities accompany every endpoint.']
    (OUT/'REPORT.md').write_text('\n'.join(report)+'\n')
    print(json.dumps({'task_endpoints':len(records),'paired_comparisons':len(pairs)}))

if __name__=='__main__':main()
