"""Fair vocabulary ablation: matched inverse-metric two-axis control."""
import json,math
from pathlib import Path
import numpy as np
from summarize import interval
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201';PAPER=ROOT/'paper/lc_20261201'

def main():
    summary=json.loads((OUT/'summary.json').read_text());rows=summary['records'];records=[];pairs=[];lines=[]
    for size in ('125m','350m','1.3b'):
        controls=[r for r in rows if r['model']==size and r['method']=='cc_axis' and r['rho']==.75]
        if not controls:continue
        seeds={r['seed'] for r in controls}
        for method in ('cc','cc_axis','lc'):
            chosen=[r for r in rows if r['model']==size and r['method']==method and r['rho']==.75 and r['seed'] in seeds and r['points']==41 and not r['refined']]
            if len(chosen)!=len(seeds):continue
            item=dict(model=size,method=method,seeds=sorted(seeds),wt_mean=float(np.mean([r['wt_ppl'] for r in chosen])),
                      c4_mean=float(np.mean([r['c4_ppl'] for r in chosen])),both_gates=sum(r['both_gates_pass'] for r in chosen),sources=[r['source'] for r in chosen])
            records.append(item);label='CC-axis' if method=='cc_axis' else method.upper()
            lines.append(f"{size.upper()} & {label} & {len(seeds)} & {item['wt_mean']:.2f} & {item['c4_mean']:.2f} \\\\")
        for axis in controls:
            lc=next((r for r in rows if r['model']==size and r['method']=='lc' and r['rho']==.75 and r['seed']==axis['seed'] and r['points']==41 and not r['refined']),None)
            if lc is None:continue
            a=json.loads((ROOT/axis['source']).read_text());b=json.loads((ROOT/lc['source']).read_text())
            assert a['calibration_sha256']==b['calibration_sha256'] and a['allocation']==b['allocation']
            ap,bp=a['preparation'],b['preparation'];assert ap['kind']==bp['kind']
            # Windows/Linux JSON newline bytes differ; compare the full parsed
            # manifest, including every binary moment digest and pair list.
            if 'preparation' in ap:assert ap['preparation']==bp['preparation']
            else:assert ap==bp
            for corpus,block in [('validation',4),('c4_heldout',1)]:
                d=np.asarray(b[corpus]['window_nll'])-np.asarray(a[corpus]['window_nll'])
                pairs.append(dict(model=size,seed=axis['seed'],corpus=corpus,lc_over_cc_axis_ppl_ratio=float(np.exp(d.mean())),ci95_ratio=interval(d,block),
                                  cc_axis_source=axis['source'],lc_source=lc['source']))
    if not records:return
    payload=dict(status='completed' if sum(r['method']=='cc_axis' for r in rows)==7 else 'partial',records=records,paired_comparisons=pairs,
                 scope='Stronger axis-selection control, 75% retention, same pair groups/subset, calibration, allocation and joint LS; 3 seeds on 125M/350M and seed 0 on 1.3B.')
    (OUT/'axis_control_summary.json').write_text(json.dumps(payload,indent=2)+'\n')
    (PAPER/'table_axes.tex').write_text('\\begin{tabular}{llrrr}\n\\toprule OPT & Selection & Seeds & WT & C4\\\\\n\\midrule\n'+'\n'.join(lines)+'\n\\bottomrule\n\\end{tabular}\n')
    narrative=[]
    for size in ('125m','350m','1.3b'):
        axis=next((r for r in records if r['model']==size and r['method']=='cc_axis'),None)
        lc=next((r for r in records if r['model']==size and r['method']=='lc'),None)
        if axis and lc:
            narrative.append(f"On OPT-{size.upper()}, CC-axis passes both gates in {axis['both_gates']}/{len(axis['seeds'])} evaluated seeds, versus {lc['both_gates']}/{len(lc['seeds'])} for LC. LC lowers mean WikiText PPL by {100*(1-lc['wt_mean']/axis['wt_mean']):.2f}\\% relative to this stronger control.")
    if any(r['model']=='1.3b' and r['method']=='cc_axis' and r['both_gates'] for r in records):
        narrative.append('In particular, the stronger 1.3B axis-only control already satisfies the +10\\% gate at this budget: LC improves its quality margin, rather than uniquely enabling a passing endpoint.')
    (PAPER/'axis_narrative.tex').write_text(' '.join(narrative)+'\n')
    report=['# Stronger axis-only control','',payload['scope'],'','| Model | Method | Seeds | WT PPL | C4 PPL | Both gates |','|---|---|---:|---:|---:|---:|']
    for r in records:report.append(f"| OPT-{r['model']} | {r['method']} | {len(r['seeds'])} | {r['wt_mean']:.4f} | {r['c4_mean']:.4f} | {r['both_gates']}/{len(r['seeds'])} |")
    report+=['','[Per-seed paired intervals and source records](axis_control_summary.json). All data are development evidence; this ablation was declared before observing its scores.']
    (OUT/'AXIS_CONTROL.md').write_text('\n'.join(report)+'\n')
    print(json.dumps({'axis_controls':sum(r['method']=='cc_axis' for r in rows),'comparisons':len(pairs)}))

if __name__=='__main__':main()
