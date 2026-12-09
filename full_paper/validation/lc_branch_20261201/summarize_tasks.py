"""Replay imported-LC downstream scores and match exact existing task items."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from validation.lc_20261201.summarize_tasks import interval,METRICS
OUT=ROOT/'validation/results/lc_branch_20261201/downstream'
OLD=ROOT/'validation/results/lc_20261201/downstream'


def main():
    OUT.mkdir(exist_ok=True);records=[];pairs=[];sources={}
    for p in OUT.glob('opt*.json'):
        r=json.loads(p.read_text())
        if r['status']!='completed':continue
        sources[p.relative_to(ROOT).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
        row={'model':r['model'],'method':'imported LC'}
        for task,(metric,n) in METRICS.items():
            samples=r['result']['samples'][task];assert len(samples)==n
            values={s['doc_id']:s for s in samples};assert len(values)==n
            score=float(np.mean([s[metric] for s in samples]))
            assert abs(score-r['result']['results'][task][metric+',none'])<1e-12
            row[task]={'accuracy_pct':100*score,'correct':int(round(score*n)),'items':n}
            for name,points in [('dense',41),('cc',41),('lc',41),('lc',1)]:
                bp=OLD/f"opt{r['model']}_{name}_g{points}.json";b=json.loads(bp.read_text())
                sources[bp.relative_to(ROOT).as_posix()]=hashlib.sha256(bp.read_bytes()).hexdigest()
                bv={s['doc_id']:s for s in b['result']['samples'][task]};assert values.keys()==bv.keys()
                assert all(all(values[i][k]==bv[i][k] for k in ('doc_hash','prompt_hash','target_hash')) for i in values)
                delta=np.array([values[i][metric]-bv[i][metric] for i in sorted(values)])
                pairs.append(dict(model=r['model'],task=task,baseline=name,baseline_points=points,
                                  difference_pp=float(100*delta.mean()),ci95_pp=interval(delta),
                                  improved=int((delta==1).sum()),regressed=int((delta==-1).sum())))
        records.append(row)
    summary=dict(status='completed' if len(records)==2 else 'in_progress',records=records,paired_comparisons=pairs,
                 source_sha256=sources,scope='Full PIQA and ARC-Easy; imported grid41, seed0, 75%; secondary development evidence, no equivalence or multiplicity-adjusted claim.')
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'task_endpoints':len(records),'records':records}))


if __name__=='__main__':main()
