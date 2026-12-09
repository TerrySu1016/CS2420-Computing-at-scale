"""Combine frozen coarse evidence with the declared adaptive development extension."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from ccpack.frontier import tile_cap
R=ROOT/'validation/results';METHODS=['graph_sensitive','cc_sensitive']

def main():
    coarse_path=R/'phase4_curves.jsonl';fine_path=R/'phase4_refined.jsonl'
    coarse_all=list(map(json.loads,coarse_path.read_text().splitlines()));fine_all=list(map(json.loads,fine_path.read_text().splitlines()))
    coarse=[r for r in coarse_all if r['status']=='completed'];fine=[r for r in fine_all if r['status']=='completed']
    assert len(coarse)==54 and len(fine)==42
    prior=json.loads((R/'phase4_curve_summary.json').read_text());assert prior['ledger_sha256']==digest(coarse_path)
    ratios=[.89,.88,.84,5/6,.83,.82,.81]
    key=lambda r:(r['config']['recipe'],r['config']['rho'],r['config']['seed'])
    assert {key(r) for r in fine}=={(m,r,s) for m in METHODS for r in ratios for s in range(3)}
    rows=[r for r in coarse+fine if r['config']['recipe'] in METHODS];assert len(rows)==len({key(r) for r in rows})==78
    old=list(map(json.loads,(R/'phase3.jsonl').read_text().splitlines()));dense=next(r for r in old if r['status']=='completed' and r['config']['recipe']=='dense')
    for r in fine:
        method,_,seed=key(r)
        reference=next(x for x in coarse if x['config']['recipe']=='graph_sensitive' and x['config']['seed']==seed and x['config']['rho']==.875)
        assert r['calibration_sha256']==reference['calibration_sha256'] and r['moment_sha256']==reference['moment_sha256']
        assert r['validation_sha256']==dense['validation_sha256'] and r['no_gradient_retraining'] is True
        for source_name,source_hash in r['code_sha256'].items():
            assert digest(ROOT/'validation/source_snapshots'/(source_hash+Path(source_name).suffix))==source_hash
        sensitivity_name='graph_sensitivity' if method=='graph_sensitive' else 'sensitivity'
        sensitivity_phase='phase4' if method=='graph_sensitive' else 'phase3'
        assert r['sensitivity_sha256']==digest(ROOT/f'.cache/proposalc/{sensitivity_phase}/{sensitivity_name}_seed{seed}.json')
        assert r['hardware']['tiles']==tile_cap(r['config']['rho'])
        if method=='graph_sensitive':
            widths=r['allocation'];assert len(widths)==12 and all(1536<=w<=3072 and w%128==0 for w in widths)
            actual=1728+12*sum(w//128 for w in widths)
            assert sum(math.ceil(m/128)*math.ceil(n/128) for m,n in r['hardware']['shapes'].values())==actual
            assert r['hardware']['runtime_gather'] is False
        else:
            assert len(r['allocation'])==72
            actual=0
            for layer in r['layers']:
                m,n=layer['shape'];count=r['allocation'][layer['key']]
                assert layer['groups']==count and layer['retained_values']==m*count
                assert layer['paired_groups']==n-count and layer['singleton_groups']==2*count-n
                actual+=math.ceil(m/128)*math.ceil(count/128)
        assert actual==r['hardware']['tiles'] and r['hardware']['head_tiles']==2358
        for split in ['validation','c4_heldout']:
            nll=np.array(r[split]['window_nll']);assert np.isfinite(nll).all() and len(nll)==(122 if split=='validation' else 64)
            assert r[split]['windows']==len(nll) and r[split]['scored_tokens']==len(nll)*2047
            assert r[split]['dropped_tail_tokens']==(1193 if split=='validation' else 0)
            assert math.isclose(np.exp(nll.mean()),r[split]['ppl'],rel_tol=1e-12)
        assert r['heldout_sha256']==dense['heldout_sha256']
    rng=np.random.default_rng(242041);draws=rng.integers(0,64,size=(10000,64));series=[];pairs=[]
    all_ratios=sorted({r['config']['rho'] for r in rows})
    get=lambda m,r:sorted([x for x in rows if x['config']['recipe']==m and x['config']['rho']==r],key=lambda x:x['config']['seed'])
    for method in METHODS:
        for rho in all_ratios:
            rr=get(method,rho);assert len(rr)==3
            s={'method':method,'nominal_ratio':rho,'tiles':rr[0]['hardware']['tiles'],'realized_ratio':rr[0]['hardware']['tiles']/5184}
            for split in ['validation','c4_heldout']:
                p=[r[split]['ppl'] for r in rr];s[split]={'ppl':p,'mean_ppl':float(np.mean(p)),'max_relative_ppl':max(p)/dense[split]['ppl']}
            excess=np.array([r['c4_heldout']['window_nll'] for r in rr]).mean(0)-np.array(dense['c4_heldout']['window_nll'])
            s['c4_ratio']=float(np.exp(excess.mean()));s['c4_ratio_conditional_95_ci']=np.exp(np.quantile(excess[draws].mean(1),[.025,.975])).tolist();series.append(s)
    for rho in all_ratios:
        a,b=get('cc_sensitive',rho),get('graph_sensitive',rho)
        delta=np.array([r['c4_heldout']['window_nll'] for r in a])-np.array([r['c4_heldout']['window_nll'] for r in b]);averaged=delta.mean(0)
        pairs.append({'rho':rho,'per_seed_nll_difference':delta.mean(1).tolist(),'mean_nll_difference':float(delta.mean()),
                      'conditional_95_ci':np.quantile(averaged[draws].mean(1),[.025,.975]).tolist()})
    frontiers=[]
    for tolerance in [.05,.1]:
        for criterion in ['validation','c4_heldout','both']:
            selected={}
            for method in METHODS:
                valid=[s for s in series if s['method']==method and all(s[k]['max_relative_ppl']<=1+tolerance for k in (['validation','c4_heldout'] if criterion=='both' else [criterion]))]
                chosen=min(valid,key=lambda x:x['tiles']) if valid else {'tiles':5184,'nominal_ratio':1.}
                selected[method]={k:chosen[k] for k in ['tiles','nominal_ratio']}
            ref=selected['graph_sensitive']['tiles'];cc=selected['cc_sensitive']['tiles']
            frontiers.append({'ppl_tolerance':tolerance,'criterion':criterion,'selected':selected,'equal_clock_extra_work_allowance':ref-cc,
                              'ideal_linear_gain_including_head':(ref+2358)/(cc+2358)-1})
    result={'complete':True,'primary_points':78,'new_refined_points':42,'coarse_ledger_sha256':digest(coarse_path),'refined_ledger_sha256':digest(fine_path),
            'summary_source_sha256':digest(Path(__file__)),
            'launch_manifest_sha256':digest(ROOT/'validation/refinement_launch.json'),'series':series,'paired_c4':pairs,'matched_quality_frontiers':frontiers,
            'refinement_status':'Adaptive development extension after coarse outcomes. None of these data are a fresh confirmation set.',
            'interval_scope':'10,000 paired C4 document resamples conditional on the three fixed calibration pipelines; not population-seed intervals or multiplicity-adjusted tests.'}
    (R/'phase4_refined_summary.json').write_text(json.dumps(result,indent=2))
    lines=['# Refined development frontier','',result['refinement_status'],'',
           'The primary comparison contains 78 points across two methods, thirteen realized budgets and three calibration seeds. The separate fixed-CC coarse ablation brings the combined campaign to 96 completed points (84 new, 12 historical references).','',
           '| Method | Nominal budget | Actual retention | Tiles | WT PPL, seeds 0 / 1 / 2 | C4 PPL, seeds 0 / 1 / 2 |','|---|---:|---:|---:|---|---|']
    for s in series:lines.append(f'| {s["method"]} | {s["nominal_ratio"]:.4%} | {s["realized_ratio"]:.4%} | {s["tiles"]} | '+' / '.join(f'{v:.4f}' for v in s['validation']['ppl'])+' | '+' / '.join(f'{v:.4f}' for v in s['c4_heldout']['ppl'])+' |')
    lines+=['','## Same-quality break-even','',
            'Every development seed must pass. Select only measured points, without interpolation. Extra-work allowance is in equal-time tile units at equal clock; it excludes a complete input schedule. Provisioned frontend area and any global clock loss must be charged separately.','',
            '| PPL limit | Criterion | Channel tiles | CC tiles | CC extra-work allowance | Ideal gain including head |','|---:|---|---:|---:|---:|---:|']
    for f in frontiers:lines.append(f'| +{f["ppl_tolerance"]:.0%} | {f["criterion"]} | {f["selected"]["graph_sensitive"]["tiles"]} | {f["selected"]["cc_sensitive"]["tiles"]} | {f["equal_clock_extra_work_allowance"]} | {f["ideal_linear_gain_including_head"]:.3%} |')
    lines+=['','## Paired C4 NLL: CC minus channel','',result['interval_scope'],'',
            '| Budget | Mean difference [95% CI] |','|---:|---:|']
    for p in pairs:lines.append(f'| {p["rho"]:.4%} | {p["mean_nll_difference"]:.6f} [{p["conditional_95_ci"][0]:.6f}, {p["conditional_95_ci"][1]:.6f}] |')
    lines+=['','![Refined quality curve](./figures/phase4/refined_curves.png)','',
            'See [the declared refinement](./REFINEMENT_PROTOCOL.md), [raw refined ledger](./results/phase4_refined.jsonl), and [hardware frontend measurement](./HARDWARE_FRONTEND_REPORT.md).','']
    (ROOT/'validation/REFINED_CURVES_REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    fig,axes=plt.subplots(1,2,figsize=(11,4.4),layout='constrained');plt.rcParams['pdf.fonttype']=42
    for method,label,color in [('graph_sensitive','Adaptive channel + LS','#484848'),('cc_sensitive','Adaptive CC + LS','#237B75')]:
        ss=sorted([x for x in series if x['method']==method],key=lambda x:x['tiles']);tiles=[x['tiles']+2358 for x in ss]
        axes[0].plot(tiles,[x['validation']['mean_ppl']/dense['validation']['ppl'] for x in ss],'-o',ms=4,color=color,label=label)
        y=np.array([x['c4_ratio'] for x in ss]);ci=np.array([x['c4_ratio_conditional_95_ci'] for x in ss]);axes[1].errorbar(tiles,y,yerr=np.array([y-ci[:,0],ci[:,1]-y]),fmt='-o',ms=4,capsize=2,color=color,label=label)
    for ax,title in zip(axes,['WT validation: development means','C4 development: conditional document CIs']):
        ax.set(xlabel='Linear tiles including unchanged head; stalls excluded',ylabel='PPL / dense PPL',title=title);ax.axhline(1.05,color='gray',ls=':');ax.axhline(1.1,color='gray',ls='--');ax.grid(alpha=.15);ax.legend(fontsize=8)
    out=ROOT/'validation/figures/phase4';out.mkdir(parents=True,exist_ok=True);fig.savefig(out/'refined_curves.png',dpi=180);fig.savefig(out/'refined_curves.pdf');plt.close(fig)
    print(json.dumps(frontiers,indent=2))

if __name__=='__main__':main()
