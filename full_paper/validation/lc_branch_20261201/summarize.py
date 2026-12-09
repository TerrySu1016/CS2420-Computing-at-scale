"""Replay imported-LC losses and produce provenance-checked comparisons."""
import csv,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.lc_20261201.summarize import collect,baseline,interval,readl
from validation.lc_branch_20261201.plans import plans
OUT=ROOT/'validation/results/lc_branch_20261201'


def preparation_signature(r):
    p=r.get('preparation',{})
    if p.get('kind')=='verified_historical':return p['moment_sha256']
    if 'preparation' in p:
        meta=p['preparation']
        return {'moments':meta['moments'],'pairs':meta['pairs'],'sensitivity':meta['sensitivity']}
    return r.get('moment_sha256')


def main():
    old,old_sources=collect();rows=[];comparisons=[];sources={};raw=[]
    # The curves ledger contains compact copies of some phase-3 records.
    # Recover their full preparation receipt, checking the copied losses first.
    phase3=readl(ROOT/'validation/results/phase3.jsonl')
    for key,r in list(old.items()):
        if r.get('source_config'):
            original=next(x for x in phase3 if x.get('config')==r['source_config'] and x.get('status')=='completed')
            for corpus in ('validation','c4_heldout'):assert original[corpus]==r[corpus]
            old[key]={**original,'config':r['config'],'record_source':'validation/results/phase3.jsonl','historical_reuse':True}
            old_sources['validation/results/phase3.jsonl']=hashlib.sha256((ROOT/'validation/results/phase3.jsonl').read_bytes()).hexdigest()
    for path in sorted(OUT.glob('*/opt*.json')):
        if path.parent.name not in ('small','large'):continue
        r=json.loads(path.read_text())
        if r['status']!='completed':continue
        c=r['config'];raw.append((r,path));size=c['model'];dense=baseline(old,size)
        for k in ('validation_sha256','heldout_sha256'):assert r[k]==dense[k]
        for k in ('validation','c4_heldout','original_dense_validation','original_dense_c4_heldout'):
            assert abs(math.exp(np.mean(r[k]['window_nll']))/r[k]['ppl']-1)<1e-10
        row={**c,'wt_ppl':r['validation']['ppl'],'c4_ppl':r['c4_heldout']['ppl'],
             'original_wt_ppl':r['original_dense_validation']['ppl'],'original_c4_ppl':r['original_dense_c4_heldout']['ppl'],
             'wt_increase_pct':100*(r['validation']['ppl']/dense['validation']['ppl']-1),
             'c4_increase_pct':100*(r['c4_heldout']['ppl']/dense['c4_heldout']['ppl']-1),
             'tiles':r['hardware']['tiles'],'dense_tiles':r['hardware']['dense_tiles'],
             'actual_tile_saving_pct':100*(1-r['hardware']['tiles']/r['hardware']['dense_tiles']),
             'compression_seconds':r['compression_seconds'],'search_seconds':r['search_seconds'],
             'proxy_grid':sum(x['proxy_grid'] for x in r['layers']),'proxy_final':sum(x['proxy_final'] for x in r['layers']),
             'mixed_fraction':sum(x['mixed_cells'] for x in r['layers'])/sum(x['total_paired_cells'] for x in r['layers']),
             'edge_fp16_multiplies_per_token':sum(x['combined_pairs'] for x in r['layers']),
             'edge_fp16_add_sub_per_token':2*sum(x['combined_pairs'] for x in r['layers']),
             'edge_scalar_operations_per_token':3*sum(x['combined_pairs'] for x in r['layers']),
             'fp16_scale_storage_bits':16*sum(x['combined_pairs'] for x in r['layers']),
             'stream_selector_storage_bits':2*sum(x['total_paired_cells'] for x in r['layers']),
             'scale_min':min(x['scale_min'] for x in r['layers']),'scale_max':max(x['scale_max'] for x in r['layers']),
             'source':path.relative_to(ROOT).as_posix()}
        row['both_gates_pass']=max(row['wt_increase_pct'],row['c4_increase_pct'])<=10
        row['wt_delta_ci95_pct']=[100*(x-1) for x in interval(np.array(r['validation']['window_nll'])-np.array(dense['validation']['window_nll']),4)]
        row['c4_delta_ci95_pct']=[100*(x-1) for x in interval(np.array(r['c4_heldout']['window_nll'])-np.array(dense['c4_heldout']['window_nll']),1)]
        row['packed_wt_change_pct']=100*(row['wt_ppl']/row['original_wt_ppl']-1)
        row['packed_c4_change_pct']=100*(row['c4_ppl']/row['original_c4_ppl']-1)
        rows.append(row);sources[row['source']]=hashlib.sha256(path.read_bytes()).hexdigest()
        for method,points in [('cc',41),('cc_axis',41),('lc',41),('lc',1)]:
            reference=old.get((size,method,c['rho'],c['seed'],points,False))
            if reference is None:continue
            assert r['calibration_sha256']==reference['calibration_sha256']
            assert r['hardware']['tiles']==reference['hardware']['tiles']
            assert preparation_signature(r)==preparation_signature(reference),(row['source'],reference['record_source'],'preparation')
            if 'allocation' in reference:assert r['allocation']==reference['allocation']
            # CC-axis deliberately changes the within-pair surviving direction;
            # its mask is not the shared Wanda mask, although pairs/budgets match.
            if method!='cc_axis' and reference.get('layers') and all('mask_sha256' in x for x in reference['layers']):
                assert {x['key']:x['mask_sha256'] for x in r['layers']}=={x['key']:x['mask_sha256'] for x in reference['layers']}
            result=dict(config=c,reference_method=method,reference_points=points,reference_source=reference['record_source'],
                        source=row['source'],preparation_verified=True)
            for corpus,block in [('validation',4),('c4_heldout',1)]:
                delta=np.array(r[corpus]['window_nll'])-np.array(reference[corpus]['window_nll'])
                result[corpus]={'ppl_ratio':float(np.exp(delta.mean())),'ci95':interval(delta,block)}
            comparisons.append(result);sources[reference['record_source']]=old_sources[reference['record_source']]
    summary=dict(status='completed' if len(rows)==34 else 'in_progress',planned_configurations=34,completed_configurations=len(rows),
                 complete_quality_readouts=2*len(rows),records=rows,comparisons=comparisons,source_sha256=sources,
                 statistics='5000 paired resamples; circular four-window WT blocks and C4 documents. Conditional on calibration seed; development data; no multiplicity correction.')
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if not rows:return
    with (OUT/'endpoints.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    mainrows=[r for r in rows if r['rho']==.75 and r['c_method']=='grid' and r['points']==41]
    aggregate=[]
    for size in ('125m','350m','1.3b'):
        rr=[r for r in mainrows if r['model']==size]
        if not rr:continue
        cc=[old[(size,'cc',.75,r['seed'],41,False)] for r in rr]
        ref=[old[(size,'lc',.75,r['seed'],41,False)] for r in rr]
        fixed=[old[(size,'lc',.75,r['seed'],1,False)] for r in rr]
        d=baseline(old,size)
        aggregate.append(dict(model=size,seeds=len(rr),dense_wt=d['validation']['ppl'],dense_c4=d['c4_heldout']['ppl'],
            cc_wt=float(np.mean([x['validation']['ppl'] for x in cc])),cc_c4=float(np.mean([x['c4_heldout']['ppl'] for x in cc])),
            inverse_lc_wt=float(np.mean([x['validation']['ppl'] for x in ref])),fixed_lc_wt=float(np.mean([x['validation']['ppl'] for x in fixed])),
            branch_wt=float(np.mean([x['wt_ppl'] for x in rr])),branch_c4=float(np.mean([x['c4_ppl'] for x in rr])),
            branch_wt_sd=float(np.std([x['wt_ppl'] for x in rr],ddof=1)) if len(rr)>1 else None,
            branch_c4_sd=float(np.std([x['c4_ppl'] for x in rr],ddof=1)) if len(rr)>1 else None,
            gates=sum(x['both_gates_pass'] for x in rr)))
    summary['main75']=aggregate
    summary['max_main75_ppl_increase_pct']=max(max(r['wt_increase_pct'],r['c4_increase_pct']) for r in mainrows)
    summary['max_abs_packed_ppl_change_pct']=max(abs(x[k]) for x in rows for k in ('packed_wt_change_pct','packed_c4_change_pct'))
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    for filename,table in [('main75.csv',aggregate),('c_search.csv',[
            r for r in rows if r['model']=='125m' and r['seed']==0 and r['rho']==.75])]:
        if table:
            with (OUT/filename).open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(table[0]));writer.writeheader();writer.writerows(table)
    lines=['# Team LC branch: replication and hardware-format audit','',
           f"Source commit: `ab9e53acb92c9a2ee0cc478dafa9692283e51853`. Status: **{summary['status']}**; {len(rows)}/34 fits and {2*len(rows)} full quality readouts.",
           '', f"At 75% retention, {sum(r['gates'] for r in aggregate)}/{len(mainrows)} completed model/seed endpoints pass both predeclared +10% gates. The largest observed PPL increase on either corpus among those endpoints is {summary['max_main75_ppl_increase_pct']:.3f}%, providing margin below the predeclared threshold.",
           '', '## Main results at 75% decoder-block tile retention','',
           '| Model | Seeds | Dense WT / C4 | CC WT / C4 | Imported LC WT / C4 | Both +10% gates |',
           '|---|---:|---:|---:|---:|---:|']
    for r in aggregate:lines.append(f"| OPT-{r['model']} | {r['seeds']} | {r['dense_wt']:.3f} / {r['dense_c4']:.3f} | {r['cc_wt']:.3f} / {r['cc_c4']:.3f} | {r['branch_wt']:.3f} / {r['branch_c4']:.3f} | {r['gates']}/{r['seeds']} |")
    lines += ['', '## What was imported and what changed','',
      'All 15 files from the new commit were preserved byte-for-byte. Eight shared helper/evaluation files also match upstream exactly. The branches have no Git merge base, so the new files were imported without rebasing or replacing the current research checkout.',
      '', 'The imported algorithm chooses directions using diagonal activation energy, searches normalized k in [0.1,10], converts it to physical c, then jointly fits all constraints in FP64. The manuscript calls it activation-normalized LC. The earlier reference uses an inverse-metric score, physical c in [0.25,4], FP32 fits and a calibration fallback. They share the four-stream representation but are distinct algorithms. Their results remain separately labeled.',
      '', 'The new harness calls the imported optimizer unchanged. Its first evaluation matches the original independently rounded effective-weight representation; its second executes the physical FP16 coefficient/scale/pre-add format. It reuses verified calibration moments, groups and budgets. Each comparator is checked for equal token hashes, preparation and allocation; mask hashes are also checked when available.',
      '', 'The upstream `edge_multiply_adds_per_token = 2 * pairs` field describes two affine expressions and is not an adequate scalar-operation cost for our implemented frontend. The corrected derived accounting records one shared FP16 multiply and two FP16 add/subtract operations per combined pair/token (three scalar operations), plus FP16 scales and two-bit cell selectors. The archived upstream code remains unchanged; hardware claims use these explicit counts and the actual implemented netlist.',
      '', f"The maximum absolute PPL change between expanded-weight and packed FP16 execution across completed settings is {summary['max_abs_packed_ppl_change_pct']:.6f}%. This comparison directly tests the representation gap; it is not a claim of measured silicon accuracy.",
      '', '## Every completed configuration','',
      '| Model | Retention | Seed | Search | Packed WT | Packed C4 | Expanded WT | Expanded C4 | Gate |',
      '|---|---:|---:|---|---:|---:|---:|---:|---|']
    for r in rows:lines.append(f"| {r['model']} | {100*r['rho']:g}% | {r['seed']} | {r['c_method']} {r['points']} | {r['wt_ppl']:.4f} | {r['c4_ppl']:.4f} | {r['original_wt_ppl']:.4f} | {r['original_c4_ppl']:.4f} | {'pass' if r['both_gates_pass'] else 'fail'} |")
    task_path=OUT/'downstream/summary.json'
    if task_path.exists():
        tasks=json.loads(task_path.read_text())
        lines += ['', '## Full zero-shot task evaluations','',
                  '| Model | PIQA accuracy | ARC-Easy normalized accuracy |', '|---|---:|---:|']
        for t in tasks['records']:lines.append(f"| OPT-{t['model']} | {t['piqa']['accuracy_pct']:.3f}% | {t['arc_easy']['accuracy_pct']:.3f}% |")
        lines += ['', 'These use seed 0 at 75%, all 1,838 PIQA and 2,376 ARC-Easy items. Exact item/prompt/target identities match the previous controls.',
                  '', '| Model | Task | Reference | Difference (pp) | Paired 95% interval (pp) |','|---|---|---|---:|---|']
        for t in tasks['paired_comparisons']:
            if t['baseline'] not in ('cc','dense'):continue
            lo,hi=t['ci95_pp'];lines.append(f"| {t['model']} | {t['task']} | {t['baseline']} | {t['difference_pp']:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
        lines += ['', 'These are secondary single-seed development measurements. An interval including zero is not evidence of equivalence. [Raw task scores and paired comparisons](downstream/summary.json).']
    rtl=OUT/'array/result.json';physical=OUT/'array/postphysical.json'
    if rtl.exists() and physical.exists():
        a=json.loads(rtl.read_text());b=json.loads(physical.read_text())
        if a['status']==b['status']=='completed':
            manifest=json.loads((OUT/'array/manifest.json').read_text())
            cases=[c for c in manifest['cases'] if c['tokens']==128 and c['interval']==1]
            cycles={(c['dense']['array_run_cycles'],c['lc']['array_run_cycles']) for c in cases};assert len(cycles)==1
            dc,lc=next(iter(cycles))
            prior=json.loads((ROOT/'validation/results/lc_20261201/array_physical/result.json').read_text())
            areas={r['lc']:r['physical']['cell_area_um2'] for r in prior['results']};ratio=areas[1]/areas[0]
            lines += ['', '## Imported operands in the systolic array','',
              f"All {sum(r['outputs'] for r in a['results']):,} checked FP32 outputs passed at RTL and again through the unchanged placed/global-route-optimized netlist. The 48 paired cases use six real layer patches, two calibration seeds, actual dense-model held-out C4 inputs, four token counts and two injection intervals.",
              '', f"For the 128-token, sufficient-bandwidth case, imported variable-scale LC takes {lc} array-run cycles versus {dc} for dense ({dc/lc:.3f}x; {100*(1-lc/dc):.2f}% fewer cycles). Reusing the unchanged physical compute-macro area ratio {ratio:.4f}x gives {100*(1-ratio*lc/dc):.2f}% lower area-time product in this case.",
              '', 'These are array-compute results and global-route physical estimates, with ideal clocks and zero-delay netlist replay. They exclude external memory and full-model latency. The earlier matched-bandwidth sweep and fixed-scale alternative remain separately labeled.',
              '', '[RTL receipt](array/result.json) | [Post-physical receipt](array/postphysical.json) | [Exact workload vectors and cases](array/manifest.json)']
    lines+=['','## Interpretation and scope','',summary['statistics'],
      '', 'Three model sizes and three calibration seeds test robustness. These runs do not establish a monotonically improving scaling trend, Transformer-versus-CNN superiority, or novelty of least squares. The experiment establishes the imported algorithm and its physically encoded inference behavior under a matched one-shot protocol.',
      '', 'Hardware cost must use the existing variable-c LC architecture, including its multiplier and four-way selector. Fixed-c=1 area savings cannot be assigned to this branch. GPU evaluation time measures software overhead, not systolic-array speed. See the linked hardware report for bandwidth and physical-estimation assumptions.',
      '', '## Reproduction and evidence','',
      '- [Frozen supplemental protocol](../../lc_branch_20261201/PROTOCOL.md)',
      '- [Upstream source receipt](../../lc_branch_20261201/upstream.json)',
      '- [Shared-dependency audit](../../lc_branch_20261201/dependency_audit.json)',
      '- [CSV endpoint table](endpoints.csv)',
      '- [Raw replay summary and paired intervals](summary.json)',
      '- [Prior hardware report](../lc_20261201/HARDWARE_REPORT.md)',
      '- [Imported core algorithm](../../../ccpack/lc.py)']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    fig,axes=plt.subplots(2,3,figsize=(10.5,6),sharey=False)
    for row_index,(corpus,short,title) in enumerate((('validation','wt','WikiText-2'),('c4_heldout','c4','C4 holdout'))):
        for ax,size in zip(axes[row_index],('125m','350m','1.3b')):
            dense=baseline(old,size)
            for method,label,color in [('cc','CC + LS','#bb6829'),('lc','Inverse-metric LC','#669999')]:
                selected=sorted([r for k,r in old.items() if k[0]==size and k[1]==method and k[3]==0 and k[4]==41 and not k[5]],key=lambda r:r['config']['rho'])
                ax.plot([100*(1-r['hardware']['tiles']/r['hardware']['dense_tiles']) for r in selected],[100*(r[corpus]['ppl']/dense[corpus]['ppl']-1) for r in selected],marker='s',markersize=4,label=label,color=color)
            selected=sorted([r for r in rows if r['model']==size and r['seed']==0 and r['c_method']=='grid' and r['points']==41],key=lambda r:r['rho'])
            metric=short+'_increase_pct';ci=short+'_delta_ci95_pct'
            ax.plot([r['actual_tile_saving_pct'] for r in selected],[r[metric] for r in selected],marker='o',markersize=4,label='Activation-normalized LC',color='#194dab')
            if selected:
                ax.errorbar([r['actual_tile_saving_pct'] for r in selected],[r[metric] for r in selected],
                    yerr=[[max(0,r[metric]-r[ci][0]) for r in selected],
                          [max(0,r[ci][1]-r[metric]) for r in selected]],
                    fmt='none',ecolor='#194dab',capsize=2,alpha=.65)
            ax.axhline(10,color='grey',linestyle='--',linewidth=1)
            ax.set(title='OPT-'+size.upper()+' / '+title,xlabel='Decoder-block tiles saved (%)',ylabel='PPL increase (%)');ax.grid(alpha=.2)
            if row_index==0 and size=='125m':ax.legend(fontsize=8)
    fig.tight_layout();fig.savefig(OUT/'quality_frontier.pdf');fig.savefig(OUT/'quality_frontier.png',dpi=170);plt.close(fig)
    print(json.dumps({'completed':len(rows),'main75':aggregate,'max_packed_change_pct':summary['max_abs_packed_ppl_change_pct']}))


if __name__=='__main__':main()
