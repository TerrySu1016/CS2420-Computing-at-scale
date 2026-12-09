"""Replay matched-bandwidth counters and connect implemented area to cycles."""
import csv, hashlib, json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lc_20261201'
PAPER=ROOT/'paper/lc_20261201'
FORMATS={'dense':0,'lc':1,'lc_fixed':2}
LABELS={'dense':'Dense','lc':'LC, shared c','lc_fixed':'LC, c=1'}

def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    manifest=read(OUT/'bandwidth/manifest.json');replay=read(OUT/'bandwidth/result.json')
    assert replay['status']=='completed' and replay['manifest_sha256']==sha(OUT/'bandwidth/manifest.json')
    assert len(replay['results'])==6 and all(r['status']=='passed' for r in replay['results'])
    physical=read(OUT/'array_physical/result.json');assert physical['status']=='completed'
    mapped=read(OUT/'array_mapped/result.json');assert mapped['status']=='completed'
    post_path=OUT/'array_postphysical/result.json'
    post=read(post_path) if post_path.exists() else {'status':'pending'}
    if post['status']=='completed':
        assert len(post['results'])==3 and post['manifest_sha256']==sha(OUT/'array/manifest.json')
        for p in post['results']:
            assert p['status']=='passed' and p['physical_sha256']==sha(OUT/f"array_physical/lc{p['lc']}/physical.v")
        checked=sum(p['checked_outputs'] for p in post['results'])
        assert checked==sum(p['checked_outputs'] for p in mapped['results'])
        (PAPER/'postphysical_narrative.tex').write_text(
            f'The same independent vectors also pass after physical buffer insertion and cell resizing: {checked:,} FP32 outputs match bit for bit across the three physical netlists, with unchanged cycle counters. '
            'Thus functional replay covers RTL, mapped and post-physical netlists. Gate-level replay is zero delay; timing feasibility is assessed separately, without SDF simulation.\n')
    areas={r['lc']:r['physical']['cell_area_um2'] for r in physical['results']}
    for p in physical['results']:
        m=next(r for r in mapped['results'] if r['lc']==p['lc'])
        assert m['mapped_sha256']==p['mapped_sha256']
        assert float(p['physical']['worst_slack_ns'])>0 and p['physical']['clock_period_ns']==10
    rows=[]
    for budget in (6,12,24):
        for tokens in (1,8,32,128):
            cases=[c for c in manifest['cases'] if c['activation_words_per_cycle']==budget and c['tokens']==tokens]
            assert len(cases)==6
            entry=dict(activation_words_per_cycle=budget,tokens=tokens)
            for fmt,code in FORMATS.items():
                for c in cases:
                    assert c[fmt]['total_activation_words']==tokens*48
                    assert c[fmt]['peak_activation_words_per_cycle']<=budget
                for field in ('array_run_cycles','trace_cycles'):
                    values={c[fmt][field] for c in cases};assert len(values)==1
                    entry[fmt+'_'+field]=values.pop()
                entry[fmt+'_area_ratio']=areas[code]/areas[0]
                for field in ('array_run_cycles','trace_cycles'):
                    ratio=entry[fmt+'_'+field]/entry['dense_'+field]
                    entry[fmt+'_'+field+'_speedup']=1/ratio
                    entry[fmt+'_'+field+'_area_time_ratio']=entry[fmt+'_area_ratio']*ratio
            rows.append(entry)
    with (OUT/'bandwidth_area_time.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    table=[]
    for r in rows:
        if r['tokens'] not in (32,128):continue
        table.append(f"{r['activation_words_per_cycle']} & {r['tokens']} & {r['dense_array_run_cycles']} & {r['lc_array_run_cycles']} & {r['lc_fixed_array_run_cycles']} \\\\")
    (PAPER/'table_bandwidth.tex').write_text('\\begin{tabular}{rrrrr}\n\\toprule Words/clk & Tokens & Dense & LC & LC $c=1$\\\\\n\\midrule\n'+'\n'.join(table)+'\n\\bottomrule\n\\end{tabular}\n')
    table=[]
    for fmt,code in FORMATS.items():
        p=next(r['physical'] for r in physical['results'] if r['lc']==code)
        times=[next(r for r in rows if r['activation_words_per_cycle']==24 and r['tokens']==n)[fmt+'_array_run_cycles_area_time_ratio'] for n in (32,128)]
        label=LABELS[fmt].replace('c=1','$c=1$').replace('shared c','shared $c$')
        table.append(f"{label} & {p['cell_area_um2']/1000:.1f} & {float(p['worst_slack_ns']):.2f} & {times[0]:.3f} & {times[1]:.3f} \\\\")
    (PAPER/'table_array_physical.tex').write_text('\\begin{tabular}{lrrrr}\n\\toprule Format & Area & Slack & AT$_{32}$ & AT$_{128}$\\\\\n\\midrule\n'+'\n'.join(table)+'\n\\bottomrule\n\\end{tabular}\n')
    fig,axs=plt.subplots(1,2,figsize=(7.0,2.75))
    selected=[r for r in rows if r['tokens']==128]
    for fmt,color,marker in [('lc','#146c94','o'),('lc_fixed','#ac4d25','s')]:
        axs[0].plot([r['activation_words_per_cycle'] for r in selected],[r[fmt+'_array_run_cycles_speedup'] for r in selected],marker=marker,color=color,label=LABELS[fmt])
        axs[1].plot([r['activation_words_per_cycle'] for r in selected],[r[fmt+'_array_run_cycles_area_time_ratio'] for r in selected],marker=marker,color=color,label=LABELS[fmt])
    for ax in axs:
        ax.axhline(1,color='#777777',linestyle='--',linewidth=.8);ax.set_xticks([6,12,24]);ax.set_xlabel('Original activation words / clock');ax.grid(alpha=.18)
    axs[0].set_ylabel('Array-run speedup vs dense');axs[1].set_ylabel('Area-time / dense (lower is better)')
    axs[0].legend(fontsize=8);fig.tight_layout()
    fig.savefig(PAPER/'figures/bandwidth_area_time.pdf');fig.savefig(PAPER/'figures/bandwidth_area_time.png',dpi=180);plt.close(fig)
    columns=read(OUT/'column_cost/result.json');column_rows=[]
    for count in (4,16,128):
        complete=[r for r in columns['results'] if r['rows']==count and 'physical' in r]
        if len(complete)!=4:continue
        dense=next(r['physical']['cell_area_um2'] for r in complete if r['format']==0)
        cc=next(r['physical']['cell_area_um2'] for r in complete if r['format']==1)
        for r in complete:
            p=r['physical'];column_rows.append(dict(rows=count,format=r['format'],area_um2=p['cell_area_um2'],slack_ns=float(p['worst_slack_ns']),area_over_dense=p['cell_area_um2']/dense,area_over_cc=p['cell_area_um2']/cc))
    table=[]
    for count in (4,16,128):
        group=[r for r in column_rows if r['rows']==count]
        if len(group)!=4:continue
        table.append(str(count)+' & '+' & '.join(f"{next(r['area_over_cc'] for r in group if r['format']==fmt):.3f}" for fmt in (0,1,2,3))+' \\\\')
    if table:(PAPER/'table_columns.tex').write_text('\\begin{tabular}{rrrrr}\n\\toprule Rows & Dense & CC & LC $c=1$ & LC shared\\\\\n\\midrule\n'+'\n'.join(table)+'\n\\bottomrule\n\\end{tabular}\n')
    result=dict(status='completed' if columns['status']==post['status']=='completed' else 'in_progress',bandwidth_cases=72,
        checked_outputs_per_stage=sum(r['checked_outputs'] for r in replay['results'] if r['stage']=='rtl'),
        bandwidth=rows,column_cost=column_rows,column_cost_status=columns['status'],postphysical_replay_status=post['status'],
        scope='Area-time combines global-route cell-area estimates with clocked functional cycles at the common 10 ns target. Same implemented 4x12 macro; no memory area/service, CTS, power, silicon or full-model latency.')
    (OUT/'hardware_analysis.json').write_text(json.dumps(result,indent=2)+'\n')
    report=['# Systolic implementation and measured operating limits','',result['scope'],'',
        '## Matched activation bandwidth','',
        'The same cap is imposed on **original** FP16 activation words each clock. Paired columns consume two words per issue; singleton and dense columns consume one. All cases consume 48 original words per token. A conflict-free feeder is assumed; no bank-conflict or DRAM model is hidden in the cycle count.','',
        '| Words/clock | Tokens | Dense cycles | LC cycles | LC c=1 cycles | LC c=1 area-time/dense |','|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        report.append(f"| {r['activation_words_per_cycle']} | {r['tokens']} | {r['dense_array_run_cycles']} | {r['lc_array_run_cycles']} | {r['lc_fixed_array_run_cycles']} | {r['lc_fixed_array_run_cycles_area_time_ratio']:.4f} |")
    report+=['','The original issue-interval-1 result corresponds to a common cap of 24 words/clock, sufficient for paired columns. At 12 words/clock the packed pair tile issues every second clock. This exposes why fewer MAC columns do not guarantee a similar end-to-end speedup.','',
        '## Integrated physical macro','',
        '| Format | Cell area (um^2) | Setup slack (ns) | Area / dense |','|---|---:|---:|---:|']
    for fmt,code in FORMATS.items():
        p=next(r['physical'] for r in physical['results'] if r['lc']==code)
        report.append(f"| {LABELS[fmt]} | {p['cell_area_um2']:.1f} | {float(p['worst_slack_ns']):.3f} | {areas[code]/areas[0]:.4f} |")
    report+=['','## Sharing over rows','',f"Column sweep status: **{columns['status']}**. These one-column macros include MACs, coefficient/configuration registers, selectors and LC arithmetic. They exclude full-array SRAM and cross-column fabric.",
        '', 'Their row partial-sum alignment pipeline is a boundary cost. In the connected multi-column array that pipeline is shared across columns. Do not multiply the single-column area ratios into a wider-array cost estimate; the 48-PE area-time comparison uses its own complete implementation.', '',
        '| Rows | Format | Area (um^2) | Area / CC | Slack (ns) |','|---:|---|---:|---:|---:|']
    for r in column_rows:report.append(f"| {r['rows']} | {columns['formats'][str(r['format'])]} | {r['area_um2']:.1f} | {r['area_over_cc']:.4f} | {r['slack_ns']:.3f} |")
    report+=['','## Source evidence','',
        f"Post-physical-netlist functional replay: **{post['status']}**. This audits buffer insertion and cell resizing using the existing independent array vectors; it is zero delay, not SDF timing simulation.", '',
        '- [Counters and area-time values](bandwidth_area_time.csv)',
        '- [Machine-readable analysis](hardware_analysis.json)',
        '- [Per-cycle workload manifests](bandwidth/manifest.json)',
        '- [RTL and mapped replay](bandwidth/result.json)',
        '- [48-PE physical implementation](array_physical/result.json)',
        '- [Post-physical-netlist replay](array_postphysical/result.json)',
        '- [Sharing-row sweep](column_cost/result.json)']
    (OUT/'HARDWARE_REPORT.md').write_text('\n'.join(report)+'\n')
    print(json.dumps({k:result[k] for k in ('status','checked_outputs_per_stage','column_cost_status')}))

if __name__=='__main__':main()
