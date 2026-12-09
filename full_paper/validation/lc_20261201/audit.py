"""Explicit experiment coverage; never infer completion from a live VM."""
import csv,json,hashlib
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'

def main():
    tokens=ROOT/'.cache/proposalc/tokens'
    heldout=json.loads((tokens/'c4_seed38_n64_t2048.json').read_text())['samples']
    hi={r['document_index'] for r in heldout};ht={r['text_sha256'] for r in heldout}
    separation=dict(heldout_unique_documents=len(hi),heldout_samples=len(heldout),calibration=[])
    assert len(hi)==len(heldout)==64
    for seed in (0,1,2):
        cal=json.loads((tokens/f'c4_seed{seed}_n128_t2048.json').read_text())['samples']
        item=dict(seed=seed,index_overlap=len(hi&{r['document_index'] for r in cal}),text_overlap=len(ht&{r['text_sha256'] for r in cal}),samples=len(cal))
        assert item['index_overlap']==item['text_overlap']==0
        separation['calibration'].append(item)
    (OUT/'data_separation_audit.json').write_text(json.dumps(separation,indent=2)+'\n')
    plans=[]
    def add(model,seed,rho,method='lc',points=41,refined=False):
        r=dict(model=model,seed=seed,rho=rho,method=method,points=points,refined=refined)
        if r not in plans:plans.append(r)
    for seed in (0,1,2):
        for rho in (.75,.875):add('125m',seed,rho)
        add('125m',seed,.75,points=1)
    for points in (11,21,81):add('125m',0,.75,points=points)
    add('125m',0,.75,refined=True)
    for rho in (.95,.9,.85,.8):add('125m',0,rho)
    add('125m',0,.75,method='cc')
    for model in ('125m','350m'):
        for seed in (0,1,2):add(model,seed,.75,method='cc_axis')
    add('1.3b',0,.75,method='cc_axis')
    add('350m',2,.9,method='cc')
    for model,rhos in [('350m',(.75,.875)),('1.3b',(.9,.875,.75))]:
        add(model,0,1.,method='dense')
        for seed in (0,1,2):
            for rho in rhos:
                for method in ('cc','lc'):add(model,seed,rho,method)
            add(model,seed,.75,points=1)
        if model=='350m':
            for rho in (.95,.9,.85,.8):
                for method in ('cc','lc'):add(model,0,rho,method)
    directories=[OUT,OUT/'cloud350/research',OUT/'cloud350/followup13']
    for r in plans:
        name=f"opt{r['model']}_{r['method']}_r{r['rho']:g}_s{r['seed']}_g{r['points']}"+('_refined' if r['refined'] else '')+'.json'
        candidates=[d/name for d in directories if (d/name).exists()]
        states=[(p,json.loads(p.read_text())) for p in candidates]
        found=next(((p,x) for p,x in states if x['status']=='completed'),states[0] if states else None)
        if found:
            p,x=found;r.update(status=x['status'],source=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        else:r.update(status='pending',source=None,sha256=None)
    checks={}
    for name,path in [('frontend','hardware_final/summary.json'),('array_rtl','array/result.json'),('array_mapped','array_mapped/result.json'),('array_physical','array_physical/result.json'),('array_postphysical','array_postphysical/result.json'),('column_cost','column_cost/result.json'),('matched_bandwidth','bandwidth/result.json'),('downstream','downstream/summary.json')]:
        p=OUT/path;checks[name]=json.loads(p.read_text()).get('status','unknown') if p.exists() else 'pending'
    counts={size:dict(completed=sum(r['model']==size and r['status']=='completed' for r in plans),planned=sum(r['model']==size for r in plans)) for size in ('125m','350m','1.3b')}
    completed=sum(r['status']=='completed' for r in plans)
    state=dict(updated_utc=datetime.now(timezone.utc).isoformat(),status='completed' if completed==len(plans) and all(v=='completed' for v in checks.values()) else 'in_progress',
               new_quality_endpoints_completed=completed,new_quality_endpoints_planned=len(plans),by_model=counts,checks=checks,quality_plans=plans)
    (OUT/'completion.json').write_text(json.dumps(state,indent=2)+'\n')
    with (OUT/'completion.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(plans[0]));w.writeheader();w.writerows(plans)
    print(json.dumps({k:v for k,v in state.items() if k!='quality_plans'}))

if __name__=='__main__':main()
