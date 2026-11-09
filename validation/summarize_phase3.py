"""Derive complete, auditable phase-3 tables and figures without selecting recipes."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
V=ROOT/'validation'; R=V/'results'; FIG=V/'figures/phase3'
RECIPES=['uniform_channel','uniform_cc','tile_family_cc','tile_sensitive_cc']
LABELS={'uniform_channel':'Shared-channel + LS','uniform_cc':'Uniform CC + LS',
        'tile_family_cc':'Tile-family CC + LS','tile_sensitive_cc':'Tile-sensitive CC + LS',
        'slicegpt':'SliceGPT','graph_channel':'Graph-sliced FFN + LS'}
COLORS=['#8c564b','#4878d0','#ee854a','#239b73']


def main():
    path=R/'phase3.jsonl'
    rows=[json.loads(l) for l in path.read_text(encoding='utf-8').splitlines()]
    good=[r for r in rows if r['status']=='completed']
    verified=json.loads((R/'phase3_consistency.json').read_text())
    assert verified['passed'] and verified['ledger_sha256']==hashlib.sha256(path.read_bytes()).hexdigest()
    assert len(good)==34
    graph_path=R/'phase3_graph_channel.jsonl'
    graph_rows=[json.loads(l) for l in graph_path.read_text().splitlines()]
    graphs=[r for r in graph_rows if r['status']=='completed']
    assert len(graphs)==6 and verified['graph_ledger_sha256']==hashlib.sha256(graph_path.read_bytes()).hexdigest()
    dense=next(r for r in good if r['config']['recipe']=='dense')
    def get(recipe,rho,seed,dimension=768):
        if recipe=='graph_channel':
            return next(r for r in graphs if r['config']['rho']==rho and r['config']['seed']==seed)
        return next(r for r in good if r['config']==dict(recipe=recipe,rho=rho,seed=seed,dimension=dimension))
    rng=np.random.default_rng(24203)
    draws=rng.integers(0,64,size=(5000,64))
    def paired(a,b):
        delta=np.array([x['c4_heldout']['window_nll'] for x in a])-np.array([x['c4_heldout']['window_nll'] for x in b])
        per_seed=delta.mean(axis=1)
        # Pair documents across configurations and seeds. This interval is conditional
        # on these three pipelines; it does not treat 192 observations as independent.
        document_delta=delta.mean(axis=0)
        ci=np.quantile(document_delta[draws].mean(axis=1),[.025,.975])
        return {'per_seed_mean_nll_difference':per_seed.tolist(),
                'mean_nll_difference':float(delta.mean()),
                'conditional_document_bootstrap_95_ci':ci.tolist(),
                'per_seed_ppl_ratio':np.exp(per_seed).tolist(),
                'direction':'first minus second; negative favors first',
                'interval_scope':'5000 paired document resamples of seed-averaged NLL differences; conditional on three pipelines, no calibration-seed population coverage'}
    series=[]; comparisons=[]
    for rho in [.875,.75]:
        for recipe in RECIPES+['graph_channel']:
            rr=[get(recipe,rho,s) for s in range(3)]
            q={'recipe':recipe,'rho':rho,'tiles':rr[0]['hardware']['tiles'],
               'ideal_block_ratio':rr[0]['hardware']['ideal_block_ratio'],
               'ideal_decode_with_head_ratio':rr[0]['hardware']['ideal_decode_with_head_ratio']}
            for split in ['validation','c4_heldout']:
                p=[r[split]['ppl'] for r in rr]
                inc=[v/dense[split]['ppl']-1 for v in p]
                q[split]={'ppl':p,'relative_increase':inc,'gate_passes':sum(v<=.1 for v in inc),
                          'mean_ppl':float(np.mean(p)), 'range_ppl':[min(p),max(p)]}
            q['compression_seconds']=[r['compression_seconds'] for r in rr]
            q['pytorch_parameters']=[r['parameters'] for r in rr]
            series.append(q)
        for a,b in [('uniform_cc','uniform_channel'),('tile_family_cc','uniform_cc'),
                    ('tile_sensitive_cc','tile_family_cc'),('tile_family_cc','graph_channel'),
                    ('tile_sensitive_cc','graph_channel')]:
            comparisons.append({'rho':rho,'first':a,'second':b,**paired([get(a,rho,s) for s in range(3)],[get(b,rho,s) for s in range(3)])})
    slices=[]
    for dim in [672,576,512]:
        rr=[get('slicegpt',1.,s,dim) for s in range(3)]
        assert len({r['hardware']['tiles'] for r in rr})==1
        slices.append({'dimension':dim,'tiles':rr[0]['hardware']['tiles'],
                       'shortcut_tiles':rr[0]['hardware']['shortcut_tiles'],
                       'ideal_block_ratio':rr[0]['hardware']['ideal_block_ratio'],
                       'ideal_decode_with_head_ratio':rr[0]['hardware']['ideal_decode_with_head_ratio'],
                       'validation_ppl':[r['validation']['ppl'] for r in rr],
                       'c4_heldout_ppl':[r['c4_heldout']['ppl'] for r in rr],
                       'parameters':[r['parameters'] for r in rr],
                       'compression_seconds':[r['compression_seconds'] for r in rr]})
    mechanism=[]
    for seed in range(3):
        rr=[get(recipe,rho,seed) for recipe in RECIPES[1:] for rho in [.875,.75]]
        x=[r['mean_calibration_local_nmse'] for r in rr]
        y=[math.log(r['c4_heldout']['ppl']/dense['c4_heldout']['ppl']) for r in rr]
        statistic=float(spearmanr(x,y).statistic)
        mechanism.append({'seed':seed,'n':6,'spearman_rho':statistic,
                          'points':[dict(recipe=r['config']['recipe'],rho=r['config']['rho'],mean_local_nmse=a,c4_excess_mean_nll=b) for r,a,b in zip(rr,x,y)]})
    costs=[]
    for seed in range(3):
        c=json.loads((ROOT/f'.cache/proposalc/phase3/cache_seed{seed}.json').read_text())
        s=json.loads((ROOT/f'.cache/proposalc/phase3/sensitivity_seed{seed}.json').read_text())
        costs.append({'seed':seed,'dense_moment_seconds':c['calibration_seconds'],
                      'ria_partition_seconds':sum(c['pair_seconds'].values()),'sensitivity_seconds':s['seconds'],
                      'preparation_peak_allocated_MiB':c['peak_allocated_MiB']})
    all_good=good+graphs
    joint=[{'recipe':q['recipe'],'rho':q['rho']} for q in series
           if q['validation']['gate_passes']==q['c4_heldout']['gate_passes']==3 and q['ideal_decode_with_head_ratio']>=1.2]
    joint += [{'recipe':'slicegpt','dimension':q['dimension']} for q in slices
              if q['ideal_decode_with_head_ratio']>=1.2 and all(x/s['ppl']<=1.1 for key,s in [('validation_ppl',dense['validation']),('c4_heldout_ppl',dense['c4_heldout'])] for x in q[key])]
    summary={'model':'OPT-125M','complete_model_runs':len(all_good),'original_matrix_runs':34,'graph_addendum_runs':6,
             'failed_attempts':len(rows)+len(graph_rows)-len(all_good),
             'dense':{k:dense[k]['ppl'] for k in ['validation','c4_heldout']},
             'series':series,'slicegpt':slices,'paired_c4_comparisons':comparisons,
             'joint_quality_and_ideal_decode_target_recipes':joint,
             'secondary_calibration_correlation':mechanism,'separate_preparation_costs':costs,
             'peak_model_run_allocated_MiB':max(r['peak_allocated_MiB'] for r in all_good),
             'total_recorded_model_compression_and_eval_seconds':sum(r['compression_seconds']+r['validation']['evaluation_seconds']+r['c4_heldout']['evaluation_seconds'] for r in all_good),
             'ledger_sha256':verified['ledger_sha256'],'heldout_sha256':verified['holdout_sha256'],
             'graph_ledger_sha256':verified['graph_ledger_sha256'],
             'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (R/'phase3_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    lines=['# Phase 3: complete result tables','',
           'All 34 original full-model evaluations and six graph-sliced FFN addendum controls are included. PPL is lower-is-better. Seeds identify calibration and pipeline randomness, not independently trained checkpoints.','',
           f'Dense: WikiText-2 validation **{dense["validation"]["ppl"]:.6f}**, fresh document-disjoint C4 sample **{dense["c4_heldout"]["ppl"]:.6f}**. The latter is sampled from the pinned training shard, not the official C4 validation benchmark.','',
           '## Per-seed moderate-budget results','',
           '| Value-slot retention | Recipe | Seed | Block tiles | WT validation PPL | WT increase | C4 holdout PPL | C4 increase |',
           '|---:|---|---:|---:|---:|---:|---:|---:|']
    for q in series:
        for s in range(3):
            lines.append(f'| {q["rho"]:.1%} | {LABELS[q["recipe"]]} | {s} | {q["tiles"]:,} | {q["validation"]["ppl"][s]:.6f} | {q["validation"]["relative_increase"][s]:.2%} | {q["c4_heldout"]["ppl"][s]:.6f} | {q["c4_heldout"]["relative_increase"][s]:.2%} |')
    lines+=['','Uniform recipes match retained input columns in every matrix. Tile-aligned recipes match the global number of value slots, weighted by output rows. These are not identical local sparsity constraints. Equal ideal tile work does not establish equal area, clock, memory traffic or speed.','',
            'The graph-sliced control uses FFN widths 2,496 and 1,920 while leaving attention dense. It matches the respective global value budgets. At 75% it matches aligned CC at 3,888 tiles; at 87.5% it uses 4,608 tiles versus CC\'s 4,536. It requires neither per-cell selectors nor runtime input gathers. Its explicit addendum was declared after the five early seed-0 uniform/dense evaluations, before SliceGPT and allocation outcomes, and does not change CC recipes.','',
            '## Unchanged quality gate: no more than 10% PPL increase','',
            '| Retention | Recipe | WT passes / 3 | C4 passes / 3 | Ideal block work ratio | Decode work ratio including head |',
            '|---:|---|---:|---:|---:|---:|']
    for q in series:
        lines.append(f'| {q["rho"]:.1%} | {LABELS[q["recipe"]]} | {q["validation"]["gate_passes"]} | {q["c4_heldout"]["gate_passes"]} | {q["ideal_block_ratio"]:.6f} | {q["ideal_decode_with_head_ratio"]:.6f} |')
    lines+=['','## Paired C4 comparisons','',
            'Negative mean token NLL difference favors the first recipe. Conditional 95% intervals use 5,000 paired document resamples after averaging each document difference across the three seeds. They do not quantify uncertainty over new calibration seeds, checkpoints or model families. No multiplicity-adjusted hypothesis test is claimed.','',
            '| Retention | First minus second | Seed 0 NLL difference | Seed 1 | Seed 2 | Mean [conditional 95% CI] |',
            '|---:|---|---:|---:|---:|---:|']
    for q in comparisons:
        a,b,c=q['per_seed_mean_nll_difference'];lo,hi=q['conditional_document_bootstrap_95_ci']
        lines.append(f'| {q["rho"]:.1%} | {LABELS[q["first"]]} minus {LABELS[q["second"]]} | {a:.6f} | {b:.6f} | {c:.6f} | {q["mean_nll_difference"]:.6f} [{lo:.6f}, {hi:.6f}] |')
    lines+=['','## SliceGPT at actual transformed cost','',
            '| Residual width | Seed | Block tiles incl. shortcuts | Shortcut tiles | Stored parameters | Ideal block ratio | WT validation PPL | C4 holdout PPL |',
            '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for q in slices:
        for s in range(3):lines.append(f'| {q["dimension"]} | {s} | {q["tiles"]:,} | {q["shortcut_tiles"]:,} | {q["parameters"][s]:,} | {q["ideal_block_ratio"]:.6f} | {q["validation_ppl"][s]:.6f} | {q["c4_heldout_ppl"][s]:.6f} |')
    lines+=['','The language head costs another 2,358 tiles in all these models. SliceGPT uses the pinned official implementation on common C4 calibration, with the final width restored and head unsliced. This is not a reproduction of the paper\'s complete reported protocol. Its residual-width fraction is not a CC input-column fraction. The original dense model has 125,239,296 stored parameters; untied/rotated embedding and head storage must be included for this SliceGPT representation. CC evaluation retains dense-shaped tensors with zeros and does not itself implement a packed storage/inference kernel.','',
            '## Secondary mechanism association','',
            '| Seed | CC recipe/budget points | Spearman correlation: mean local NMSE vs C4 excess NLL |',
            '|---:|---:|---:|']
    for q in mechanism:lines.append(f'| {q["seed"]} | {q["n"]} | {q["spearman_rho"]:.6f} |')
    lines+=['','Mean local NMSE averages all 72 block matrices, including zero error in unchanged matrices. This small, heterogeneous recipe set mixes budgets and allocation scopes; correlations are descriptive, not evidence of predictive generalization or causality.','',
            '## Resource accounting','',
            '| Seed | Dense moment collection (s) | RIA full-pair partition (s) | 48 sensitivity interventions (s) |',
            '|---:|---:|---:|---:|']
    for c in costs:lines.append(f'| {c["seed"]} | {c["dense_moment_seconds"]:.1f} | {c["ria_partition_seconds"]:.1f} | {c["sensitivity_seconds"]:.1f} |')
    lines+=['','| Recipe | Budget or width | Per-recipe preparation/solve seconds, seeds 0 / 1 / 2 |',
            '|---|---:|---|']
    for q in series:lines.append(f'| {LABELS[q["recipe"]]} | {q["rho"]:.1%} | '+ ' / '.join(f'{t:.1f}' for t in q['compression_seconds'])+' |')
    for q in slices:lines.append(f'| SliceGPT | {q["dimension"]} | '+' / '.join(f'{t:.1f}' for t in q['compression_seconds'])+' |')
    lines+=['',f'Maximum allocated GPU memory among full-model runs: **{summary["peak_model_run_allocated_MiB"]:.1f} MiB**. All runs used the local RTX 3060 Laptop GPU. No paid GPU was used.','',
            'CC/channel per-recipe time includes cache verification/loading and solves, but excludes the separately reported dense calibration/RIA preparation and sensitivity work. SliceGPT time includes its calibration/rotation. Initial checkpoint loading is excluded; end-to-end times are not directly comparable by reading only the solve column.','',
            'Full provenance, per-window losses, actual shapes, allocations and hashes remain in the [original append-only ledger](./results/phase3.jsonl) and [graph-control ledger](./results/phase3_graph_channel.jsonl). See the [verified consistency record](./results/phase3_consistency.json) and [hardware bounds](./results/phase3_hardware_bounds.json).','']
    (V/'PHASE3_RESULT_TABLES.md').write_text('\n'.join(lines),encoding='utf-8')

    FIG.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'ps.fonttype':42,
                         'axes.spines.top':False,'axes.spines.right':False})
    def save(fig,name):
        fig.savefig(FIG/(name+'.png'),dpi=180,bbox_inches='tight')
        fig.savefig(FIG/(name+'.pdf'),bbox_inches='tight');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    for ax,split,title in zip(axes,['validation','c4_heldout'],['WikiText-2 validation','Fresh C4 documents']):
        for recipe,color,marker in zip(RECIPES+['graph_channel'],COLORS+['#444444'],['s','o','D','^','X']):
            qq=sorted([q for q in series if q['recipe']==recipe],key=lambda q:q['tiles'])
            x=[q['tiles'] for q in qq]
            y=[np.mean(q[split]['ppl'])/dense[split]['ppl'] for q in qq]
            ax.plot(x,y,color=color,marker=marker,label=LABELS[recipe])
            for q in qq:ax.scatter([q['tiles']]*3,np.array(q[split]['ppl'])/dense[split]['ppl'],color=color,s=18,alpha=.5)
        key=split+'_ppl'
        ax.plot([q['tiles'] for q in slices],[np.mean(q[key])/dense[split]['ppl'] for q in slices],color='#9565ad',marker='P',label='SliceGPT (actual shapes)')
        for q in slices:ax.scatter([q['tiles']]*3,np.array(q[key])/dense[split]['ppl'],color='#9565ad',s=18,alpha=.5)
        ax.scatter([5184],[1.],color='black',marker='*',s=100,label='Dense')
        ax.axhline(1.1,color='#555555',ls='--',lw=1,label='10% quality gate')
        ax.set(title=title,xlabel='128 x 128 block-linear tiles (lower is less work)',ylabel='PPL / dense PPL (log scale)',yscale='log')
        ax.grid(axis='y',alpha=.2,which='both')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.suptitle('Quality and modeled block-linear work\nLines connect three-seed means; small dots show individual seeds',fontsize=12)
    fig.legend(handles,labels,loc='outside lower center',ncol=3,fontsize=9)
    save(fig,'quality_vs_tile_work')

    fig,axes=plt.subplots(2,2,figsize=(11,7),layout='constrained')
    focused=['uniform_cc','tile_family_cc','tile_sensitive_cc','graph_channel']
    for row,split in enumerate(['validation','c4_heldout']):
        for col,rho in enumerate([.875,.75]):
            ax=axes[row,col]
            qq=[next(q for q in series if q['recipe']==recipe and q['rho']==rho) for recipe in focused]
            for x,(q,color) in enumerate(zip(qq,[COLORS[1],COLORS[2],COLORS[3],'#777777'])):
                values=100*np.array(q[split]['relative_increase'])
                ax.bar(x,values.mean(),color=color,alpha=.7,width=.65)
                ax.scatter(x+np.linspace(-.16,.16,3),values,color='black',s=20,zorder=3)
            ax.axhline(10,color='#555555',ls='--',lw=1)
            ax.set(xticks=range(4),xticklabels=[name+'\n'+f'{q["tiles"]:,} tiles' for name,q in zip(['Uniform CC','Tile family','Tile sensitive','Graph FFN'],qq)],
                   ylabel='PPL increase over dense (%)',title=f'{"WT validation" if row==0 else "Fresh C4"}; {rho:.1%} global value retention')
            ax.tick_params(axis='x',labelsize=9);ax.grid(axis='y',alpha=.2)
    fig.suptitle('Budget allocation and graph-consistent pruning\nBars: three-seed means; dots: individual seeds; dashed line: 10% gate',fontsize=12)
    save(fig,'aligned_budget_quality')

    fig,axes=plt.subplots(2,3,figsize=(13,5.9),layout='constrained')
    families=['self_attn.q_proj','self_attn.k_proj','self_attn.v_proj','self_attn.out_proj','fc1','fc2']
    for i,rho in enumerate([.875,.75]):
        for seed in range(3):
            a=get('tile_sensitive_cc',rho,seed)['allocation']
            matrix=np.array([[a[f'{layer}.{name}']/(3072 if name=='fc2' else 768) for layer in range(12)] for name in families])
            ax=axes[i,seed];im=ax.imshow(matrix,vmin=.5,vmax=1.,cmap='viridis',aspect='auto')
            ax.set(title=f'{rho:.1%} global value budget; seed {seed}',xticks=range(12),xlabel='Transformer block',yticks=range(6),yticklabels=['Q','K','V','Attention out','FFN 1','FFN 2'])
    fig.colorbar(im,ax=axes.ravel().tolist(),shrink=.8,label='Retained input-column fraction')
    save(fig,'sensitivity_allocations')

    fig,ax=plt.subplots(figsize=(6.5,4.5),layout='constrained')
    for q,color in zip(mechanism,COLORS):
        ax.scatter([p['mean_local_nmse'] for p in q['points']],[p['c4_excess_mean_nll'] for p in q['points']],label=f'Seed {q["seed"]}: rank correlation {q["spearman_rho"]:.2f}',color=color)
    ax.set(xlabel='Mean calibration local NMSE (all 72 matrices)',ylabel='C4 mean token NLL increase over dense',title='Secondary analysis: six CC settings per seed')
    ax.legend(fontsize=9);ax.grid(alpha=.2)
    save(fig,'calibration_association')
    print(json.dumps({'complete_model_runs':40,'dense':summary['dense'],'series':series,'slicegpt':slices,'peak_allocated_MiB':summary['peak_model_run_allocated_MiB']},indent=2))


if __name__=='__main__':main()
