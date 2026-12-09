"""Generate the abstract and report overview from the complete quality matrix."""
import json,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'validation/results/lc_20261201';PAPER=ROOT/'paper/lc_20261201'

def main():
    rows=json.loads((OUT/'summary.json').read_text())['records'];grouped=[]
    for size in ('125m','350m','1.3b'):
        dense=next(r for r in rows if r['model']==size and r['method']=='dense')
        item={'model':size,'dense':dense}
        for name,method,points in [('cc','cc',41),('lc','lc',41),('fixed','lc',1)]:
            group=[r for r in rows if r['model']==size and r['method']==method and r['points']==points and r['rho']==.75 and not r['refined']]
            assert len(group)==3 and {r['seed'] for r in group}=={0,1,2},(size,name,len(group))
            item[name]={'wt':statistics.mean(r['wt_ppl'] for r in group),'c4':statistics.mean(r['c4_ppl'] for r in group),'gates':sum(r['both_gates_pass'] for r in group),'seeds':3}
        item['work_saved_pct']=group[0]['whole_linear_saving_pct'];grouped.append(item)
    reductions=[100*(1-r['lc']['wt']/r['cc']['wt']) for r in grouped]
    gates=sum(r['lc']['gates'] for r in grouped);fixed=sum(r['fixed']['gates'] for r in grouped)
    post=OUT/'array_postphysical/result.json'
    stages='RTL, mapped and post-physical-netlist stages' if post.exists() and json.loads(post.read_text())['status']=='completed' else 'RTL and mapped-netlist level'
    abstract=(
        'Column combining (CC) packs multiple input columns into fewer systolic-array columns, but ordinary collision pruning can degrade a pretrained Transformer without recovery training. '
        'We study linear-combination CC (LC): each packed cell chooses one of two original inputs or two shared sum/difference streams and stores one coefficient. '
        'Shared-scale selection and joint constrained least squares fit this representation without gradient updates. '
        f'Across three calibration seeds at 75\\% decoder-block tile retention, LC lowers mean WikiText-2 perplexity relative to compensated ordinary CC by {reductions[0]:.1f}\\%, {reductions[1]:.1f}\\% and {reductions[2]:.1f}\\% on OPT-125M, OPT-350M and OPT-1.3B; {gates}/9 endpoints meet a predeclared +10\\% perplexity gate on both evaluation corpora. '
        'A matched inverse-metric axis-only control separates the benefit of mixed directions from the selection score. '
        f'Fixing the shared scale to one removes its multiplier and still passes {fixed}/9 dual gates; on OPT-350M, this variant matches dense aggregate accuracy on full PIQA and ARC-Easy evaluations. '
        f'The implemented 48-PE array is verified at {stages}. At 128 tokens with sufficient original-input bandwidth, fixed-scale LC takes 435 array-run cycles versus 568 for dense (1.306$\\times$) and lowers the implemented compute macro\'s estimated area--time product by 9.37\\%. '
        'A matched-bandwidth sweep identifies where this gain disappears. These results establish a practical one-shot CC representation and its compute-macro tradeoff, with full-model quality evaluated on GPUs and hardware acceleration evaluated separately.'
    )
    (PAPER/'abstract_results.tex').write_text(abstract+'\n')
    fixed_text=(f'Fixed $c=1$ passes both gates in {fixed}/9 endpoints. Its three-seed mean WikiText perplexities are '
                +', '.join(f"{r['fixed']['wt']:.2f}" for r in grouped)
                +' on OPT-125M, OPT-350M and OPT-1.3B, respectively, compared with '
                +', '.join(f"{r['lc']['wt']:.2f}" for r in grouped)
                +' for learned scales. On OPT-125M, mean C4 perplexity is 23.93 versus 23.81, illustrating that the small differences can favor either choice. The shared multiplier is therefore not required for the main quality gain in these evaluated models.')
    (PAPER/'fixed_narrative.tex').write_text(fixed_text+'\n')
    overview=['## Main findings','',
        'LC retains more of a pretrained OPT model\'s quality by giving each packed coefficient four input directions instead of two. The fixed c=1 form retains the useful mixed directions while removing the shared multiplier. All fits use calibration data and closed-form reconstruction, with zero gradient updates.','',
        '**Recommended next prototype:** fixed-c=1 LC at 75% decoder-block tile retention, with the shared RIA-style pairs, integer CC allocation and joint LS used here. This is a development-data recommendation: retain the learned-c results as the stronger reconstruction reference and require the measured original-input bandwidth before predicting an array speedup. The recommendation follows the completed quality and cost comparison; it does not replace the predeclared learned-c main experiment.','',
        'The following PPL values are means over calibration seeds 0, 1 and 2 at **75% decoder-block tile retention**. Each cell lists WikiText-2 / C4 PPL; lower is better. Dense is the corresponding uncompressed model.','',
        '| Model | Dense | Ordinary CC + LS | LC, learned shared c | LC, c=1 | LC dual gates |','|---|---:|---:|---:|---:|---:|']
    for r in grouped:
        d=r['dense'];overview.append(f"| OPT-{r['model'].upper()} | {d['wt_ppl']:.3f} / {d['c4_ppl']:.3f} | {r['cc']['wt']:.3f} / {r['cc']['c4']:.3f} | {r['lc']['wt']:.3f} / {r['lc']['c4']:.3f} | {r['fixed']['wt']:.3f} / {r['fixed']['c4']:.3f} | {r['lc']['gates']}/3 |")
    overview+=['',
        'These methods share calibration examples, groups, selected pairs, layer allocation, coefficient-slot counts and joint compensation. The stronger CC-axis ablation also matches LC\'s direction-selection score. On 125M and 350M it fails the dual gate at this budget while LC passes all seeds; its 1.3B seed-0 endpoint passes, so the larger-model LC result is a better quality margin rather than a uniquely passing format. See [the complete matched control](AXIS_CONTROL.md).','',
        '**Downstream evidence:** OPT-350M, seed 0, c=1 retains 64.527% PIQA accuracy and 40.362% ARC-Easy normalized accuracy, matching the dense aggregate scores. Compared with ordinary CC, improvements are +1.687 percentage points [0.381, 2.992] and +2.315 points [1.052, 3.577] in descriptive paired 95% intervals. Predictions differ from dense despite equal totals. This is one calibration seed on two tasks, not an equivalence test. See [the task report](downstream/REPORT.md).','',
        f'**Systolic evidence:** the connected 4x12 FP16/FP32 macro passes an independent integer floating-point oracle at {stages}. At 128 tokens and a common cap of 24 original activation words/clock, c=1 takes 435 cycles versus 568 for dense: 23.42% fewer cycles, or 1.306x speedup. Combining the same macro\'s global-route cell area and common-clock cycle count gives 9.37% lower compute area-time. At 12 words/clock the cycle comparison is 562 versus 568, and area-time is worse than dense. See [the full hardware report](HARDWARE_REPORT.md).','',
        '**What the work reduction means:** at this budget, whole-linear tile work falls by '+', '.join(f"{r['work_saved_pct']:.2f}% on OPT-{r['model'].upper()}" for r in grouped)+'. The unchanged vocabulary head and embedding projections are included. These counts are distinct from a full-model wall-time measurement.','',
        '**Scope and contribution:** this is an implemented one-shot CC format, a controlled study of its reconstruction benefit, and a validated hardware feasibility/cost result. Least squares, vector directions and shared arithmetic are established components. The completed protocol covers one Transformer family at three sizes; it does not establish Transformer-versus-CNN superiority, silicon energy, or a measured end-to-end GPU/accelerator speedup. The reused evaluation pools are development evidence.','',
        '**Reproduction:** [protocol](../../lc_20261201/PROTOCOL.md), [reproduction guide](../../../paper/lc_20261201/REPRODUCE.md), [completion audit](completion.json), [encoded-payload backup index](payload_index.json), and [paper PDF](../../../output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf).','',
        '## Detailed measurements','']
    p=OUT/'REPORT.md';text=p.read_text();heading,body=text.split('\n',1)
    if '\n## Detailed measurements\n' in body:body=body.split('\n## Detailed measurements\n',1)[1]
    p.write_text(heading+'\n\n'+'\n'.join(overview)+body)
    (OUT/'headline_summary.json').write_text(json.dumps({'models':grouped,'lc_main_dual_gate_passes':gates,'lc_fixed_dual_gate_passes':fixed,'paired_seeds':[0,1,2]},indent=2)+'\n')
    print(json.dumps({'main_gates':gates,'fixed_gates':fixed,'wt_reduction_pct':reductions}))

if __name__=='__main__':main()
