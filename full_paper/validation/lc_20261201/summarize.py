"""Replay raw NLL, pair matched comparisons, and generate paper inputs."""
import csv,hashlib,json,math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
PAPER=ROOT/'paper/lc_20261201'

def readl(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()] if path.exists() else []

def collect():
    rows={};sources={}
    historical=[('125m','phase3.jsonl'),('125m','phase4_curves.jsonl'),
                ('350m','opt350_phase4.jsonl'),('350m','opt350_refined.jsonl'),
                ('350m','checklist_20261130/opt350_cc_completion.jsonl')]
    for size,name in historical:
        path=ROOT/'validation/results'/name
        for r in readl(path):
            if r.get('status')!='completed':continue
            c=r['config'];recipe=c.get('recipe')
            if recipe not in ('dense','tile_sensitive_cc','cc_sensitive'):continue
            method='dense' if recipe=='dense' else 'cc'
            config=dict(model=size,seed=c.get('seed',0),rho=1. if method=='dense' else c['rho'],method=method,points=41,refined=False)
            key=(size,method,config['rho'],config['seed'],41,False)
            if all(k in r for k in ('validation','c4_heldout')):
                if method=='dense' and 'hardware' not in r:
                    assert size=='125m'
                    r['hardware']={'tiles':5184,'dense_tiles':5184,'head_tiles':2358,'derivation':'12 blocks, hidden 768, 128-square tile formula; full vocabulary head.'}
                rows[key]={**r,'config':config,'record_source':str(path.relative_to(ROOT)),'historical_reuse':True}
    for directory in [OUT,OUT/'cloud350/research',OUT/'cloud13/research',OUT/'cloud13b/research',OUT/'cloud350/followup13']:
        for path in sorted(directory.glob('opt*.json')):
            r=json.loads(path.read_text())
            if r.get('status')!='completed':continue
            c=r['config'];key=tuple(c[k] for k in ('model','method','rho','seed','points','refined'))
            rows[key]={**r,'record_source':str(path.relative_to(ROOT)),'historical_reuse':False}
    for key,r in rows.items():
        for corpus in ('validation','c4_heldout'):
            nll=np.asarray(r[corpus]['window_nll']);ppl=math.exp(float(nll.mean()))
            assert abs(ppl-r[corpus]['ppl'])<1e-7*max(ppl,1),r['record_source']
        sources[r['record_source']]=hashlib.sha256((ROOT/r['record_source']).read_bytes()).hexdigest()
    return rows,sources

def baseline(rows,size):
    candidates=[r for k,r in rows.items() if k[0]==size and k[1]=='dense']
    return next((r for r in candidates if not r['historical_reuse']),candidates[0] if candidates else None)

def interval(delta,blocks=1):
    delta=np.asarray(delta);rng=np.random.default_rng(24201201)
    if blocks==1:idx=rng.integers(0,len(delta),size=(5000,len(delta)))
    else:
        starts=rng.integers(0,len(delta),size=(5000,math.ceil(len(delta)/blocks)))
        idx=((starts[...,None]+np.arange(blocks))%len(delta)).reshape(5000,-1)[:,:len(delta)]
    return np.exp(np.quantile(delta[idx].mean(1),[.025,.975])).tolist()

def main():
    PAPER.mkdir(parents=True,exist_ok=True);figdir=PAPER/'figures';figdir.mkdir(exist_ok=True)
    rows,sources=collect();table=[];comparisons=[]
    for key,r in sorted(rows.items()):
        c=r['config'];base=baseline(rows,c['model'])
        if base is None:continue
        assert r['heldout_sha256']==base['heldout_sha256']
        assert r['validation_sha256']==base['validation_sha256']
        wt=100*(r['validation']['ppl']/base['validation']['ppl']-1)
        c4=100*(r['c4_heldout']['ppl']/base['c4_heldout']['ppl']-1)
        wt_ci=[100*(v-1) for v in interval(np.asarray(r['validation']['window_nll'])-np.asarray(base['validation']['window_nll']),4)]
        c4_ci=[100*(v-1) for v in interval(np.asarray(r['c4_heldout']['window_nll'])-np.asarray(base['c4_heldout']['window_nll']),1)]
        hw=r['hardware'];unchanged=hw.get('unchanged_linear_tiles',hw.get('head_tiles',0)+hw.get('input_output_projection_tiles',0))
        table.append(dict(**c,wt_ppl=r['validation']['ppl'],c4_ppl=r['c4_heldout']['ppl'],wt_delta_pct=wt,c4_delta_pct=c4,
                          wt_delta_ci95_pct=wt_ci,c4_delta_ci95_pct=c4_ci,
                          both_gates_pass=wt<=10 and c4<=10,tiles=hw['tiles'],dense_tiles=hw['dense_tiles'],
                          unchanged_tiles=unchanged,whole_linear_saving_pct=100*(1-(hw['tiles']+unchanged)/(hw['dense_tiles']+unchanged)),
                          compression_seconds=r.get('compression_seconds'),search_seconds=r.get('search_seconds'),source=r['record_source']))
        if c['method']!='lc':continue
        cc=rows.get((c['model'],'cc',c['rho'],c['seed'],41,False))
        if cc is None:continue
        assert cc['calibration_sha256']==r['calibration_sha256']
        assert cc['hardware']['tiles']==hw['tiles']
        comparison=dict(**c,lc_source=r['record_source'],cc_source=cc['record_source'])
        for corpus,blocks in [('validation',4),('c4_heldout',1)]:
            delta=np.asarray(r[corpus]['window_nll'])-np.asarray(cc[corpus]['window_nll'])
            comparison[corpus]=dict(ppl_ratio=float(np.exp(delta.mean())),ci95=interval(delta,blocks),paired_windows=len(delta),bootstrap_block_length=blocks)
        comparisons.append(comparison)
    summary=dict(status='snapshot',quality_rows=len(table),paired_comparisons=len(comparisons),records=table,
                 comparisons=comparisons,source_sha256=sources,
                 statistics='Paired circular 4-window block bootstrap for WikiText; paired document bootstrap for C4, 5000 resamples, seed 24201201. Intervals conditional on each calibration seed; no multiple-testing correction.',
                 development_only=True)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if table:
        with (OUT/'endpoints.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(table[0]));writer.writeheader();writer.writerows(table)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.bbox':'tight'})
    available=[s for s in ('125m','350m','1.3b') if any(r['model']==s and r['method']=='lc' for r in table)]
    fig,axes=plt.subplots(1,len(available),figsize=(4.0*len(available),3.3),squeeze=False)
    for ax,size in zip(axes[0],available):
        for method,label,color,marker in [('cc','CC + LS','#b3662f','s'),('lc','LC + LS','#146c94','o')]:
            selected=sorted([r for r in table if r['model']==size and r['method']==method and r['seed']==0 and r['points']==41 and not r['refined']],key=lambda r:r['whole_linear_saving_pct'])
            ax.plot([r['whole_linear_saving_pct'] for r in selected],[r['wt_delta_pct'] for r in selected],marker=marker,label=label,color=color)
            if selected:
                lo=[max(0,r['wt_delta_pct']-r['wt_delta_ci95_pct'][0]) for r in selected]
                hi=[max(0,r['wt_delta_ci95_pct'][1]-r['wt_delta_pct']) for r in selected]
                ax.errorbar([r['whole_linear_saving_pct'] for r in selected],[r['wt_delta_pct'] for r in selected],
                            yerr=[lo,hi],fmt='none',ecolor=color,capsize=2,alpha=.6)
        for method,points,label,color,marker in [('cc_axis',41,'CC-axis','#356638','D'),('lc',1,'LC, c=1','#8b4789','*')]:
            selected=[r for r in table if r['model']==size and r['method']==method and r['seed']==0 and r['rho']==.75 and r['points']==points]
            for r in selected:
                ax.errorbar([r['whole_linear_saving_pct']],[r['wt_delta_pct']],
                    yerr=[[max(0,r['wt_delta_pct']-r['wt_delta_ci95_pct'][0])],[max(0,r['wt_delta_ci95_pct'][1]-r['wt_delta_pct'])]],
                    marker=marker,markersize=8 if points==1 else 5,linestyle='none',label=label,color=color,capsize=2)
        ax.axhline(10,color='#777777',ls='--',lw=1,label='+10% gate')
        ax.set(title='OPT-'+size.upper(),xlabel='Whole-linear tile work saved (%)',ylabel='WikiText PPL increase (%)')
        ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(figdir/'quality_frontier.pdf');fig.savefig(figdir/'quality_frontier.png',dpi=180);plt.close(fig)
    mainrows=[r for r in table if r['method'] in ('cc','lc') and r['rho'] in (.75,.875,.9) and r['points']==41 and not r['refined']]
    lines=[]
    for size in available:
        d=baseline(rows,size)
        lines.append(f"OPT-{size.upper()} & 100 & Dense & -- & {d['validation']['ppl']:.2f} & {d['c4_heldout']['ppl']:.2f} & -- \\\\")
        for rho in (.75,.875,.90):
            if size in ('125m','350m') and rho==.90:continue
            for method in ('cc','lc'):
                chosen=[r for r in mainrows if r['model']==size and r['rho']==rho and r['method']==method]
                if not chosen:continue
                w=[r['wt_ppl'] for r in chosen];c4=[r['c4_ppl'] for r in chosen]
                def stat(v):return f'${np.mean(v):.2f}\\pm{np.std(v,ddof=1):.2f}$' if len(v)>1 else f'{v[0]:.2f}'
                lines.append(f"OPT-{size.upper()} & {100*rho:g} & {method.upper()} & {len(chosen)} & {stat(w)} & {stat(c4)} & {sum(r['both_gates_pass'] for r in chosen)}/{len(chosen)} \\\\")
    (PAPER/'table_main.tex').write_text('\\begin{tabular}{lllr rrr}\n\\toprule Model & Block retention (\\%) & Method & Seeds & WT PPL & C4 PPL & Both gates\\\\\n\\midrule\n'+'\n'.join(lines)+'\n\\bottomrule\n\\end{tabular}\n')
    cs=[r for r in table if r['model']=='125m' and r['method']=='lc' and r['rho']==.75 and r['seed']==0]
    (PAPER/'table_c.tex').write_text('\n'.join(f"{'41 + refine' if r['refined'] else 'fixed 1' if r['points']==1 else str(r['points'])} & {r['wt_ppl']:.4f} & {r['c4_ppl']:.4f} & {r['search_seconds']:.2f} & {r['compression_seconds']:.2f} \\\\" for r in cs)+'\n')
    cp=PAPER/'table_c.tex';cp.write_text('\\begin{tabular}{lrrrr}\n\\toprule Search & WT PPL & C4 PPL & Search & Fit total\\\\\n\\midrule\n'+cp.read_text()+'\\bottomrule\n\\end{tabular}\n')
    narrative=[]
    for size in available:
        lc=[r for r in table if r['model']==size and r['method']=='lc' and r['rho']==.75 and r['points']==41 and not r['refined']]
        cc=[r for r in table if r['model']==size and r['method']=='cc' and r['rho']==.75 and r['seed'] in {x['seed'] for x in lc}]
        if not lc or not cc:continue
        lw=np.mean([r['wt_ppl'] for r in lc]);cw=np.mean([r['wt_ppl'] for r in cc])
        lp=np.mean([r['c4_ppl'] for r in lc]);cp=np.mean([r['c4_ppl'] for r in cc])
        narrative.append(f"\\paragraph{{OPT-{size.upper()}, 75\\% block retention.}} Across {len(lc)} completed calibration seeds, LC has mean WikiText PPL {lw:.2f}, compared with {cw:.2f} for matched CC ({100*(1-lw/cw):.1f}\\% lower). Mean C4 PPL is {lp:.2f} versus {cp:.2f}. LC passes both gates in {sum(r['both_gates_pass'] for r in lc)}/{len(lc)} completed seeds; CC does so in {sum(r['both_gates_pass'] for r in cc)}/{len(cc)}. This budget saves {lc[0]['whole_linear_saving_pct']:.2f}\\% of whole-linear tile work after the unchanged head and embedding projections are charged.")
    narrative.append('These are paired representation comparisons at equal tile counts, not comparisons against an uncompensated baseline. Figure~\\ref{fig:frontier} shows the resulting quality--work frontier. Table~\\ref{tab:main} includes every completed main seed and clearly identifies partial seed counts.')
    completed13=[r for r in table if r['model']=='1.3b' and r['method']=='lc' and r['points']==41 and not r['refined'] and r['rho'] in (.75,.875,.9)]
    if len(completed13)<9:
        narrative.append(f'\\paragraph{{Execution status.}} {len(completed13)} of the nine planned main OPT-1.3B LC endpoints have completed in this snapshot. Unfinished endpoints do not enter the result means, confidence intervals or conclusions. The final matrix is determined by the frozen protocol rather than by selecting favorable outcomes.')
    (PAPER/'results_narrative.tex').write_text('\n\n'.join(narrative)+'\n')
    hardware=OUT/'hardware_final/summary.json'
    if hardware.exists():
        hd=json.loads(hardware.read_text());summary['hardware_status']=hd['status']
        summary['hardware_summary_sha256']=hashlib.sha256(hardware.read_bytes()).hexdigest()
        if hd['status']=='completed':
            hrows=[r for r in hd['results'] if r['rows']==128]
            fig,ax=plt.subplots(figsize=(4.5,2.8))
            ax.bar(['CC','LC, c=1','LC, shared c'],[r['physical']['cell_area_um2']/1000 for r in hrows],color=['#b3662f','#72a8b8','#146c94'])
            ax.set(ylabel='Frontend cell area (1000 square microns)',title='128 receivers; shared pair arithmetic')
            fig.tight_layout();fig.savefig(figdir/'frontend_area.pdf');fig.savefig(figdir/'frontend_area.png',dpi=180);plt.close(fig)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    report=['# Linear-combination column combining: experiment report','',
            'This snapshot contains only completed, replayed measurements. It is development evidence, with no recovery training.',
            '',f"Completed quality rows (including historical controls): {len(table)}; matched LC/CC pairs: {len(comparisons)}.",
            '', '| Model | Block tiles retained | Seed | Method | WT PPL | C4 PPL | Both +10% gates |',
            '|---|---:|---:|---|---:|---:|---|']
    for r in table:
        if r['method']!='lc' and r['rho'] not in (.75,.875,1.):continue
        if r['points']!=41 or r['refined']:continue
        report.append(f"| OPT-{r['model']} | {100*r['rho']:g}% | {r['seed']} | {r['method'].upper()} | {r['wt_ppl']:.4f} | {r['c4_ppl']:.4f} | {'pass' if r['both_gates_pass'] else 'fail'} |")
    report+=['','## Method and reproducibility','',
             'LC uses a shared slope per input pair, four row-specific input choices, and joint constrained anchored LS. CC receives exactly the same pairs, selected pair subset, integer allocation and calibration examples. The primary LC evaluator explicitly rounds the shared scale and pre-adds to FP16.',
             '',summary['statistics'],'',
             'Three historical calibration seeds and the reused held-out pools are development measurements. They are not independent confirmation of a newly chosen method. A shared calibration-objective fallback does not guarantee held-out improvement.',
             '', 'The 75% budget refers to decoder-block 128x128 tiles. The unchanged vocabulary head and embedding projections reduce whole-linear savings. It is not a 25% total-model latency reduction.',
             '', '## Files','',
             '- [Frozen protocol](../../lc_20261201/PROTOCOL.md)',
             '- [Machine-readable summary and paired intervals](summary.json)',
             '- [Endpoint table](endpoints.csv)',
             '- [New LC method](../../../ccpack/linear_combination.py)',
             '', 'Per-run JSON contains source identities, token hashes, raw window losses, layer diagnostics, and hashes for the physically encoded endpoints. Original papers and reports remain unchanged.']
    (OUT/'REPORT.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print(json.dumps({'records':len(table),'pairs':len(comparisons),'models':available}))

if __name__=='__main__':main()
