"""Generate fixed-scale, quality-matched work, and RTL cost supplements."""
import csv,json,math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
PAPER=ROOT/'paper/lc_20261201'

def main():
    summary=json.loads((OUT/'summary.json').read_text());rows=summary['records']
    figdir=PAPER/'figures';figdir.mkdir(exist_ok=True)
    fixed=[];lines=[]
    for size in ('125m','350m','1.3b'):
        for points in (41,1):
            selected=[r for r in rows if r['model']==size and r['method']=='lc' and r['rho']==.75 and r['points']==points and not r['refined']]
            if not selected:continue
            record=dict(model=size,points=points,seeds=sorted(r['seed'] for r in selected),
                        wt_mean=float(np.mean([r['wt_ppl'] for r in selected])),c4_mean=float(np.mean([r['c4_ppl'] for r in selected])),
                        both_gates=sum(r['both_gates_pass'] for r in selected),sources=[r['source'] for r in selected])
            fixed.append(record)
            lines.append(f"{size.upper()} & {'shared' if points==41 else '1'} & {len(selected)} & {record['wt_mean']:.3f} & {record['c4_mean']:.3f} & {record['both_gates']}/{len(selected)} \\\\")
    (PAPER/'table_fixed.tex').write_text('\\begin{tabular}{llrrrr}\n\\toprule OPT & $c$ & Seeds & WT & C4 & Gates\\\\\n\\midrule\n'+'\n'.join(lines)+'\n\\bottomrule\n\\end{tabular}\n')
    frontier=[]
    for size in ('125m','350m','1.3b'):
        for seed in (0,1,2):
            selected={}
            for method in ('cc','lc'):
                candidates=[r for r in rows if r['model']==size and r['seed']==seed and r['method']==method and r['points']==41 and not r['refined'] and r['both_gates_pass']]
                if size in ('350m','1.3b'):
                    # Historical controls on another moment collection are
                    # useful context but cannot define this matched frontier.
                    candidates=[r for r in candidates if Path(r['source']).suffix=='.json']
                if candidates:selected[method]=min(candidates,key=lambda r:r['tiles'])
            if len(selected)!=2:continue
            cc,lc=selected['cc'],selected['lc']
            if size in ('350m','1.3b'):
                a=json.loads((ROOT/cc['source']).read_text())['preparation'];b=json.loads((ROOT/lc['source']).read_text())['preparation']
                assert a['kind']==b['kind'] and a['preparation']==b['preparation']
            ratio=(cc['tiles']+cc['unchanged_tiles'])/(lc['tiles']+lc['unchanged_tiles'])
            frontier.append(dict(model=size,seed=seed,cc_rho=cc['rho'],lc_rho=lc['rho'],whole_linear_work_ratio=ratio,
                                 ideal_area_overhead_break_even_pct=100*(ratio-1),cc_source=cc['source'],lc_source=lc['source'],
                                 scope='Best observed endpoint passing both +10% gates, no interpolation; conditional tile work, not latency.'))
    gate_lines=[f"{r['model'].upper()} & {r['seed']} & {100*r['cc_rho']:g} & {100*r['lc_rho']:g} & {r['whole_linear_work_ratio']:.3f} \\\\" for r in frontier]
    (PAPER/'table_gate_work.tex').write_text('\\begin{tabular}{lrrrr}\n\\toprule OPT & Seed & CC (\\%) & LC (\\%) & $J_{\\CC}/J_{\\LC}$\\\\\n\\midrule\n'+'\n'.join(gate_lines)+'\n\\bottomrule\n\\end{tabular}\n')
    manifest=json.loads((OUT/'array/manifest.json').read_text())
    result=json.loads((OUT/'array/result.json').read_text());assert result['status']=='completed'
    measurements=[]
    for interval in (1,2):
        for tokens in (1,8,32,128):
            cases=[r for r in manifest['cases'] if r['interval']==interval and r['tokens']==tokens]
            assert len(cases)==6
            row=dict(tokens=tokens,issue_interval=interval)
            for fmt in ('dense','lc','lc_fixed'):
                runs={r[fmt]['array_run_cycles'] for r in cases};assert len(runs)==1
                row[fmt+'_run_cycles']=runs.pop()
                configs={r[fmt]['weight_config_cycles']+r[fmt]['explicit_reset_cycles'] for r in cases};assert len(configs)==1
                row[fmt+'_trace_cycles']=row[fmt+'_run_cycles']+configs.pop()
            for fmt in ('lc','lc_fixed'):
                row[fmt+'_run_speedup']=row['dense_run_cycles']/row[fmt+'_run_cycles']
                row[fmt+'_trace_speedup']=row['dense_trace_cycles']/row[fmt+'_trace_cycles']
            measurements.append(row)
    with (OUT/'array_cycles.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(measurements[0]));writer.writeheader();writer.writerows(measurements)
    selected=[r for r in measurements if r['issue_interval']==1]
    fig,ax=plt.subplots(figsize=(5.2,3.0))
    x=np.arange(len(selected));width=.25
    for j,(name,label,color) in enumerate([('dense','Dense','#777777'),('lc','LC, shared c','#146c94'),('lc_fixed','LC, c=1','#72a8b8')]):
        ax.bar(x+(j-1)*width,[r[name+'_run_cycles'] for r in selected],width,label=label,color=color)
    ax.set_xticks(x,[r['tokens'] for r in selected]);ax.set(xlabel='Tokens per 48-input patch',ylabel='Clocked array-run cycles')
    ax.legend(fontsize=8);fig.tight_layout()
    fig.savefig(figdir/'array_cycles.pdf');fig.savefig(figdir/'array_cycles.png',dpi=180);plt.close(fig)
    mechanism=[];storage=[]
    for r in rows:
        if r['method']!='lc' or r['rho']!=.75 or r['points'] not in (1,41) or r['refined']:continue
        raw=json.loads((ROOT/r['source']).read_text());layers=raw['layers']
        cells=sum(x['total_paired_cells'] for x in layers)
        cc=sum(x['cc_objective_sum'] for x in layers);lc=sum(x['selected_objective_sum'] for x in layers)
        mechanism.append(dict(model=r['model'],seed=r['seed'],points=r['points'],paired_cells=cells,
            mixed_direction_fraction=sum(x['mixed_cells'] for x in layers)/cells,
            summed_calibration_objective_ratio=lc/cc,fallback_rows=sum(x['fallback_rows'] for x in layers),
            max_constraint_residual=max(x['max_solve_relative_residual'] for x in layers),source=r['source']))
    main_diagnostic=[r for r in mechanism if r['points']==41]
    diagnostic=[r for r in main_diagnostic if r['seed']==0]
    if len(diagnostic)==3:
        mix=[100*r['mixed_direction_fraction'] for r in diagnostic]
        ratios=[100*r['summed_calibration_objective_ratio'] for r in diagnostic]
        (PAPER/'mechanism_narrative.tex').write_text(
            f'At seed 0 and 75\\% retention, {min(mix):.1f}--{max(mix):.1f}\\% of paired cells select a mixed direction across the three models. '
            f'The summed post-quantization anchored reconstruction objective is {min(ratios):.1f}--{max(ratios):.1f}\\% of matched ordinary CC\'s objective. '
            'These calibration diagnostics show that the additional directions are used and explain the local reconstruction benefit; held-out PPL supplies the separate model-quality evidence. '
            + (f'The conservative row fallback never triggers in the {len(main_diagnostic)} main 75\\% endpoints, so it does not account for the observed advantage over CC-axis.\n'
               if all(r['fallback_rows']==0 for r in main_diagnostic) else '\n'))
    for r in rows:
        if r['rho']!=.75 or r['seed']!=0 or r['method'] not in ('cc','cc_axis','lc') or r['points'] not in (1,41) or r['refined']:continue
        raw=json.loads((ROOT/r['source']).read_text())
        if 'block_shapes' not in raw['hardware']:continue
        shapes={**raw['hardware']['block_shapes'],**raw['hardware']['unchanged_shapes']}
        dense=16*sum(m*n for m,n in shapes.values());weights=dense;codes=scales=maps=0
        for d in raw['layers']:
            m,n=shapes[d['key']];p=d['combined_pairs'];g=d['packed_columns']
            weights-=16*m*(n-g);codes+=(2 if r['method']=='lc' else 1)*m*p
            scales+=16*p if r['method']=='lc' and r['points']!=1 else 0
            maps+=n*math.ceil(math.log2(n))
        storage.append(dict(model=r['model'],method=r['method'],points=r['points'],dense_linear_weight_bits=dense,
            coefficient_bits=weights,selector_bits=codes,scale_bits=scales,input_map_bits=maps,
            total_format_bits=weights+codes+scales+maps,saving_pct=100*(1-(weights+codes+scales+maps)/dense),
            scope='Ideal packed fields for decoder/head/projection linear weights, excluding padding, small headers, biases and non-linear parameters. Not serialized PyTorch checkpoint size.'))
    storage_lines=[]
    for size in ('125m','350m','1.3b'):
        group=[r for r in storage if r['model']==size]
        values=[]
        for method,points in [('cc',41),('lc',1),('lc',41)]:
            r=next((r for r in group if r['method']==method and r['points']==points),None)
            if r is None:break
            values.append(r['total_format_bits']/8/2**20)
        if len(values)==3:
            dense_mib=group[0]['dense_linear_weight_bits']/8/2**20
            storage_lines.append(size.upper()+' & '+' & '.join(f'{x:.2f}' for x in [dense_mib,*values])+' \\\\')
    (PAPER/'table_storage.tex').write_text('\\begin{tabular}{lrrrr}\n\\toprule OPT & Dense & CC & LC $c=1$ & LC shared\\\\\n\\midrule\n'+'\n'.join(storage_lines)+'\n\\bottomrule\n\\end{tabular}\n')
    payload=dict(fixed_scale=fixed,matched_quality_frontier=frontier,mechanism_diagnostics=mechanism,storage=storage,array_cycles=measurements,
                 array_checked_outputs=sum(r['checked_outputs'] for r in result['results']))
    physical=OUT/'array_physical/result.json'
    if physical.exists():
        ph=json.loads(physical.read_text());payload['integrated_physical_status']=ph['status']
        if ph['status']=='completed':
            dense=next(r for r in ph['results'] if r['lc']==0)['physical'];areas=[]
            for r in ph['results']:
                p=r['physical'];areas.append(dict(lc=r['lc'],area_um2=p['cell_area_um2'],slack_ns=float(p['worst_slack_ns']),relative_area=p['cell_area_um2']/dense['cell_area_um2']))
            payload['integrated_physical']=areas
    (OUT/'supplement.json').write_text(json.dumps(payload,indent=2)+'\n')
    md=['','## Fixed-scale hardware ablation','',
        'These runs use c=1, so the shared input multiplier and slope search disappear. They remain a follow-up development ablation, not a replacement of the prespecified main method.','',
        '| Model | c | Seeds completed | Mean WT PPL | Mean C4 PPL | Both gates |','|---|---|---:|---:|---:|---:|']
    for r in fixed:md.append(f"| OPT-{r['model']} | {'shared learned' if r['points']==41 else '1'} | {len(r['seeds'])} | {r['wt_mean']:.4f} | {r['c4_mean']:.4f} | {r['both_gates']}/{len(r['seeds'])} |")
    md+=['','## Quality-matched work opportunity','',
         'For each calibration seed, select the lowest-work *observed* ordinary-CC and LC endpoint satisfying both +10% gates. Cloud-model comparisons require identical parsed preparation manifests; historical controls on other moments are excluded. This is a development-set operating-point comparison; no unmeasured budget is interpolated, and the CC-axis control is only evaluated at 75%. The following ratios assume time proportional to whole-linear tile work and do not include LC overhead or memory stalls.','',
         '| Model | Seed | CC block retention | LC block retention | Conditional work ratio CC/LC | Area-overhead break-even |','|---|---:|---:|---:|---:|---:|']
    for r in frontier:md.append(f"| OPT-{r['model']} | {r['seed']} | {100*r['cc_rho']:g}% | {100*r['lc_rho']:g}% | {r['whole_linear_work_ratio']:.4f} | {r['ideal_area_overhead_break_even_pct']:.2f}% |")
    md+=['','## Hardware validation','',
         f"Connected 4x12 FP16/FP32 systolic RTL: all three formats passed; {payload['array_checked_outputs']:,} valid partial-sum outputs were checked against the independent integer oracle. Six endpoint patches, four token counts and two issue intervals were replayed per format.",
         '', 'Frontend RTL and mapped-netlist replay: 884,736 outputs per stage across 16/128 receivers and three formats. Nangate45/OpenROAD uses a common 10 ns target with ideal clocks and global-route parasitics.',
         '', '| Tokens | Dense run cycles | LC shared-c run cycles | LC c=1 run cycles |','|---:|---:|---:|---:|']
    for r in selected:md.append(f"| {r['tokens']} | {r['dense_run_cycles']} | {r['lc_run_cycles']} | {r['lc_fixed_run_cycles']} |")
    md+=['','The table uses issue interval 1 and includes LC precomputation. Full trace counters also include reset and weight/selector installation; both issue intervals are recorded in [array_cycles.csv](array_cycles.csv). At 128 tokens, the full local trace is 588 clocks for dense and 450 for fixed-c LC (1.307x). External memory timing is not part of this RTL trace. All formats consume the same original activation inputs.',
         '',f"Integrated macro physical flow status: **{payload.get('integrated_physical_status','not run')}**. No unfinished physical result is treated as a measured net speedup.",
         '', '- [Fixed-scale and matched-quality source records](supplement.json)',
         '- [Frontend raw implementation results](hardware_final/summary.json)',
         '- [Connected-array functional result](array/result.json)',
         '- [Connected-array workloads and counters](array/manifest.json)',
         '- [Integrated physical implementation](array_physical/result.json)']
    p=OUT/'REPORT.md';base=p.read_text(encoding='utf-8').split('\n## Fixed-scale hardware ablation')[0]
    p.write_text(base+'\n'.join(md)+'\n',encoding='utf-8')
    print(json.dumps({'fixed_rows':len(fixed),'matched_quality_pairs':len(frontier),'hardware_outputs':payload['array_checked_outputs']}))

if __name__=='__main__':main()
