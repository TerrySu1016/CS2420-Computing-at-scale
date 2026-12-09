"""Complete curve/paired-CI/frontier derivation with exact integer budgets."""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest
from ccpack.frontier import tile_cap
from ccpack.cost_bounds import routing_allowance
R=ROOT/'validation/results';FIG=ROOT/'validation/figures/phase4'
METHODS=['graph_sensitive','cc_fixed','cc_sensitive'];RATIOS=[.95,.9,.875,.85,.8,.75]
LABELS=['Sensitivity-allocated channel + LS','Fixed allocation CC + LS','Sensitivity-allocated CC + LS']

def main():
    records=list(map(json.loads,(R/'phase4_curves.jsonl').read_text().splitlines()))
    good=[r for r in records if r['status']=='completed']
    assert len(good)==54,'Curve suite incomplete'
    keys={(r['config']['recipe'],r['config']['rho'],r['config']['seed']) for r in good};assert len(keys)==54
    assert keys=={(m,r,s) for m in METHODS for r in RATIOS for s in range(3)}
    old=list(map(json.loads,(R/'phase3.jsonl').read_text().splitlines()))
    dense=next(x for x in old if x['status']=='completed' and x['config']['recipe']=='dense')
    for r in good:
        assert r['hardware']['tiles']==tile_cap(r['config']['rho'])
        for split in ['validation','c4_heldout']:
            loss=np.asarray(r[split]['window_nll']);assert np.isfinite(loss).all()
            assert math.isclose(math.exp(loss.mean()),r[split]['ppl'],rel_tol=1e-12)
            assert len(loss)==(122 if split=='validation' else 64)
        assert r['calibration_sha256']==next(x for x in old if x['status']=='completed' and x['config']['seed']==r['config']['seed'] and x['config']['recipe']=='tile_sensitive_cc')['calibration_sha256']
        if r['record_type']=='explicit_historical_reuse':
            assert r['source_ledger_sha256']==digest(R/'phase3.jsonl')
            source=next(x for x in old if x.get('config')==r['source_config'] and x['status']=='completed')
            assert all(r[k]==source[k] for k in ['validation','c4_heldout','hardware'])
    get=lambda m,r:[next(x for x in good if x['config']['recipe']==m and x['config']['rho']==r and x['config']['seed']==s) for s in range(3)]
    rng=np.random.default_rng(24204);draws=rng.integers(0,64,size=(10000,64));series=[];pairs=[]
    for m in METHODS:
        for rho in RATIOS:
            rr=get(m,rho);entry={'method':m,'nominal_ratio':rho,'tiles':rr[0]['hardware']['tiles']}
            for split in ['validation','c4_heldout']:
                p=[x[split]['ppl'] for x in rr]
                entry[split]={'ppl':p,'mean_ppl':float(np.mean(p)),'all_seed_relative_max':max(p)/dense[split]['ppl']}
            nll=np.array([x['c4_heldout']['window_nll'] for x in rr]).mean(0)-np.array(dense['c4_heldout']['window_nll'])
            entry['c4_geometric_ppl_ratio']=float(np.exp(nll.mean()))
            entry['c4_conditional_95_ci']=np.exp(np.quantile(nll[draws].mean(1),[.025,.975])).tolist()
            series.append(entry)
    for rho in RATIOS:
        for first,second in [('cc_sensitive','graph_sensitive'),('cc_fixed','graph_sensitive'),('cc_sensitive','cc_fixed')]:
            a,b=get(first,rho),get(second,rho)
            delta=np.array([r['c4_heldout']['window_nll'] for r in a])-np.array([r['c4_heldout']['window_nll'] for r in b])
            averaged=delta.mean(0);ci=np.quantile(averaged[draws].mean(1),[.025,.975])
            pairs.append({'rho':rho,'first':first,'second':second,'per_seed_nll_difference':delta.mean(1).tolist(),
                          'mean_nll_difference':float(delta.mean()),'conditional_95_ci':ci.tolist()})
    frontiers=[]
    for tolerance in [.05,.1]:
        for criterion in ['validation','c4_heldout','both']:
            picked={}
            for method in METHODS:
                eligible=[x for x in series if x['method']==method and all(x[k]['all_seed_relative_max']<=1+tolerance for k in (['validation','c4_heldout'] if criterion=='both' else [criterion]))]
                picked[method]=min(eligible,key=lambda x:x['tiles']) if eligible else {'tiles':5184,'nominal_ratio':1.,'fallback':'dense'}
            ref=picked['graph_sensitive']['tiles']
            frontiers.append({'ppl_tolerance':tolerance,'criterion':criterion,'rule':'Every development seed passes; cheapest measured budget; dense fallback',
                              'selected':{m:{'tiles':x['tiles'],'nominal_ratio':x['nominal_ratio']} for m,x in picked.items()},
                              'cc_extra_tile_cycle_allowance_vs_graph':{m:routing_allowance(ref,picked[m]['tiles']) for m in METHODS[1:]}})
    summary={'complete':True,'development_points':54,'new_evaluations':sum(r['record_type']=='new_development_evaluation' for r in good),
             'historical_references':sum(r['record_type']=='explicit_historical_reuse' for r in good),'failed_attempts':len(records)-len(good),
             'ledger_sha256':digest(R/'phase4_curves.jsonl'),'dense':{k:dense[k]['ppl'] for k in ['validation','c4_heldout']},
             'series':series,'paired_c4':pairs,'matched_quality_frontiers':frontiers,
             'ci_scope':'10,000 paired C4 document resamples, averaging each document over the three fixed pipelines; no population-seed, checkpoint, model-family or multiple-comparison coverage.',
             'cost_scope':'Actual integer linear tile counts plus explicit conditional overhead; not measured latency. Graph baseline has its own sensitivity. Eligible operator spaces differ.'}
    (R/'phase4_curve_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Phase 4: fair development curves','',f'54 points: {summary["new_evaluations"]} new evaluations and {summary["historical_references"]} exact historical references. Calibration seeds 0/1/2 are development evidence.','',
           f'Failed attempts retained separately in the ledger: {summary["failed_attempts"]}. An empty-log child-process failure completed on retry with the unchanged configuration; its cause and numeric exit code were unavailable. It is not an extra replicate.','',
           '| Budget | Method | Tiles | WT PPL (0 / 1 / 2) | C4 PPL (0 / 1 / 2) |','|---:|---|---:|---|---|']
    for x in series:lines.append(f'| {x["nominal_ratio"]:.1%} | {x["method"]} | {x["tiles"]} | '+ ' / '.join(f'{p:.4f}' for p in x['validation']['ppl'])+' | '+' / '.join(f'{p:.4f}' for p in x['c4_heldout']['ppl'])+' |')
    lines+=['','## Equal-quality break-even','',
            'Each method must pass the PPL limit for every development seed. Select only measured points; do not interpolate or hide nonmonotonic points. A zero allowance means any positive extra CC cost loses at that grid resolution. The unchanged head (2,358 tiles) cancels only in the equal-clock pairwise difference. Clock changes also affect unchanged work.','',
            '| PPL limit | Criterion | Channel tiles | Fixed CC tiles | Adaptive CC tiles | Adaptive CC extra-work allowance |','|---:|---|---:|---:|---:|---:|']
    for f in frontiers:
        s=f['selected'];lines.append(f'| +{f["ppl_tolerance"]:.0%} | {f["criterion"]} | {s["graph_sensitive"]["tiles"]} | {s["cc_fixed"]["tiles"]} | {s["cc_sensitive"]["tiles"]} | {f["cc_extra_tile_cycle_allowance_vs_graph"]["cc_sensitive"]:.0f} |')
    lines+=['','## Paired differences','',summary['ci_scope'],' Negative differences favor the first method.','',
            '| Budget | First minus second | Mean NLL difference [95% CI] |','|---:|---|---:|']
    for x in pairs:lines.append(f'| {x["rho"]:.1%} | {x["first"]} - {x["second"]} | {x["mean_nll_difference"]:.6f} [{x["conditional_95_ci"][0]:.6f}, {x["conditional_95_ci"][1]:.6f}] |')
    lines+=['',summary['cost_scope'],'','The coarse method physically slices FFN producer and consumer weights and applies LS, while CC may also compress selected attention projections. Sensitivity uses the same four calibration sequences and allocation rule, with each method measured through its own intervention. This controls allocation strength without making operator eligibility identical.','']
    (ROOT/'validation/PHASE4_CURVES.md').write_text('\n'.join(lines),encoding='utf8')
    FIG.mkdir(parents=True,exist_ok=True);plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(1,2,figsize=(12,4.4),layout='constrained')
    for method,label,color in zip(METHODS,LABELS,['#484848','#D98238','#237B75']):
        qq=sorted([x for x in series if x['method']==method],key=lambda x:x['tiles']);tiles=np.array([x['tiles'] for x in qq])
        axes[0].plot(tiles,[x['validation']['mean_ppl']/dense['validation']['ppl'] for x in qq],'-o',color=color,label=label)
        y=np.array([x['c4_geometric_ppl_ratio'] for x in qq]);ci=np.array([x['c4_conditional_95_ci'] for x in qq])
        axes[1].errorbar(tiles,y,yerr=np.array([y-ci[:,0],ci[:,1]-y]),fmt='-o',capsize=3,color=color,label=label)
    for ax,title in zip(axes,['WikiText-2 validation (mean across seeds)','C4: paired document 95% intervals']):
        ax.axhline(1.05,color='#999999',ls=':');ax.axhline(1.1,color='#777777',ls='--');ax.set(xlabel='Executed block-linear tiles (128 x 128)',ylabel='PPL / dense PPL',title=title);ax.grid(alpha=.15)
    axes[0].legend(fontsize=8);fig.savefig(FIG/'fair_curves.png',dpi=180);fig.savefig(FIG/'fair_curves.pdf');plt.close(fig)
    # Parametric overhead is explicit, not fitted to the frontend area measurement.
    fig,ax=plt.subplots(figsize=(7,4.5),layout='constrained')
    for overhead in [0.,.02,.05,.1]:
        qq=sorted([x for x in series if x['method']=='cc_sensitive'],key=lambda x:x['tiles'])
        ax.plot([(x['tiles']+2358)*(1+overhead) for x in qq],[x['c4_geometric_ppl_ratio'] for x in qq],'-o',label=f'CC: assumed total penalty {overhead:.0%}')
    qq=sorted([x for x in series if x['method']=='graph_sensitive'],key=lambda x:x['tiles'])
    ax.plot([x['tiles']+2358 for x in qq],[x['c4_geometric_ppl_ratio'] for x in qq],'--s',color='black',label='Channel reference')
    ax.axhline(1.1,color='#777777',ls=':');ax.set(xlabel='Effective linear work, including head (conditional penalty)',ylabel='C4 PPL / dense PPL',title='Overhead sensitivity; no measured system-speed claim');ax.legend(fontsize=8);ax.grid(alpha=.15)
    fig.savefig(FIG/'conditional_cost_frontier.png',dpi=180);fig.savefig(FIG/'conditional_cost_frontier.pdf');plt.close(fig)
    print(json.dumps({'complete':True,'frontiers':frontiers},indent=2))

if __name__=='__main__':main()
