"""Report completed, immutable feeder evidence and plot the interface boundary."""
from pathlib import Path
import hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/shared_feeder_20261123'


def main():
    status=json.loads((OUT/'status.json').read_text())
    assert status['status']=='completed'
    assert hashlib.sha256((OUT/'cycles.json').read_bytes()).hexdigest()==status['cycles_sha256']
    records=json.loads((OUT/'cycles.json').read_text());synth=json.loads((OUT/'synthesis.json').read_text())
    models=list(dict.fromkeys(r['model'] for r in records))
    selected=[r for r in records if r['method']=='nm_ria_lsa_ls' and r['config']['rows']==128 and r['tokens']==2048]
    summary=[]
    for model in models:
        points={(r['layout'],r['config']['input_words']):r for r in selected if r['model']==model}
        old=points['independent',192];new=points['shared',192]
        assert new['cold_cycles']==points['independent',256]['cold_cycles']
        summary.append(dict(model=model,ppl_change=new['measured_gpu_ppl']['c4_development']['relative_change_percent'],
            independent_192=old['cycle_change_percent'],shared_192=new['cycle_change_percent'],
            shared_128=points['shared',128]['cycle_change_percent'],
            latency_headroom=new['max_clock_period_increase_percent']))
    fig,axes=plt.subplots(2,3,figsize=(12.5,7),sharex=True,sharey=True)
    for ax,model in zip(axes.flat,models):
        for layout,style,label in [('independent','o--','Independent two-candidate feeds'),('shared','s-','Shared group feeds')]:
            rows=sorted((r for r in selected if r['model']==model and r['layout']==layout),key=lambda r:r['config']['input_words'])
            ax.plot([r['config']['input_words'] for r in rows],[r['cycle_change_percent'] for r in rows],style,label=label)
        ax.axhline(0,color='black',linewidth=.8);ax.grid(alpha=.2)
        ax.set_title(model.split('/')[-1]);ax.set_xticks([64,128,192,256])
    for ax in axes[-1]:ax.set_xlabel('On-chip 16-bit input words / cycle')
    for ax in axes[:,0]:ax.set_ylabel('Linear cycle change vs dense (%)')
    handles,labels=axes.flat[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=2,bbox_to_anchor=(.5,.01))
    fig.suptitle('Shared input delivery shifts the bandwidth boundary\n128 x 128 array; 2,048 tokens; RIA + LS; common assumed clock',fontsize=13)
    fig.tight_layout(rect=(0,.065,1,.93));fig.savefig(OUT/'input_boundary.png',dpi=170);plt.close(fig)
    lines=['# Shared-input systolic CC: completed hardware continuation','',
        'The new frontend reads each original CC group once and delays its overlapping candidate pairs into the existing systolic PE columns. It preserves the saved weights and row-specific selectors. All 48 actual-weight cases and 3,264 FP32 RTL outputs pass. The complete sweep contains 1,080 conditional linear-cycle records; no new PPL result is inferred from this hardware test.','',
        '**Observed result:** for three-of-four CC, external candidate delivery falls from six to four 16-bit words per group. On the declared 128-column schedule, 192 input words/cycle achieve the same linear-cycle counts as the previous independent-input design at 256 words/cycle. Internal vertical candidate wiring is still present, and the new delay registers have an explicit synthesized cost.','',
        '## Quality and cycle evidence','',
        'This table uses the existing six development endpoints, RIA + LS, 128 x 128 arrays, and 2,048 tokens per linear projection. PPL changes are measured earlier on the same compressed endpoints using GPU dense GEMMs. Both layouts have identical weights, precision, grouping, loading cost and useful MAC counts. The dense reference receives the same interface width.','',
        '| Model | Prior C4 PPL change | Independent feeds, 192 words | Shared feeds, 192 words | Shared feeds, 128 words |',
        '|---|---:|---:|---:|---:|']
    for r in summary:lines.append(f"| {r['model']} | {r['ppl_change']:+.3f}% | {r['independent_192']:+.3f}% | {r['shared_192']:+.3f}% | {r['shared_128']:+.3f}% |")
    lines+=['','Cycle changes are relative to dense; negative is fewer cycles. The 128-word cases still slow down. Sharing inputs does not guarantee a speed benefit at every bandwidth, workload, clock or area. At the favorable 192-word setting, the clock-period headroom before losing the advantage over dense is only '+f"{min(r['latency_headroom'] for r in summary):.2f}--{max(r['latency_headroom'] for r in summary):.2f}%." ,'',
        '![Input bandwidth boundary](input_boundary.png)','',
        '## What the RTL actually tested','',
        '- Actual OPT-1.3B FP16 endpoints from calibration seeds 23 and 37, all 24 FC2 layers: file/tensor SHA-256 verified, full packing round-trip checked, first eight rows and two learned groups replayed on a connected 8 x 8 tile.',
        '- 3,072 actual-weight FP32 results, plus 192 synthetic seven-of-eight results covering every deletion position. Both modes include padding, nonzero initial partial sums, and initiation intervals 1, 2 and 3.',
        '- 6,528 candidate words checked at the feeder output and 6,528 forwarded words at the top of the array, including valid zero-padding lanes. External reads exclude those padding lanes. All exact FMA and link checks pass.',
        '- Independent old input traces supply the cycle-by-cycle reference; the existing integer FP16/FP32 fused-arithmetic oracle supplies expected sums. Synthetic input vectors test execution, not language quality.','',
        '## Additional frontend cost','',
        'Yosys maps only the standalone 128-column feeder into the pinned Nangate45 typical standard-cell library. Register sharing is allowed. The reported cell area excludes SRAM, address generation, PE MACs, full-array routing and clock trees. It is not a placed/routed timing result or a whole-chip area claim.','',
        '| Group format | Original / new input words per group | Mapped flip-flops | Extra frontend cell area |',
        '|---|---:|---:|---:|']
    for r in synth:
        q=r['q'];lines.append(f"| {q-1}:{q} | {2*(q-1)} / {q} | {r['dff_bits']:,} | {r['cell_area_um2']:,.3f} um^2 |")
    lines+=['','The 7:8 hardware test is synthetic. No 7:8 large-model PPL has completed at the time of this report. The new frontend is an engineering implementation of input reuse; this experiment does not establish algorithmic novelty.','',
        '## Scope and remaining gaps','',
        'The cycle model includes all model linear projections and the full vocabulary projection, tile padding, serialized weight/metadata transport, installation, finite input service, partial-sum interfaces and fill/drain. It excludes QK/AV attention, nonlinear operations, external memory, KV cache and host work. Input service still assumes conflict-free indexed reads: there is no implemented banked activation SRAM. Common PE count and an assumed common clock do not mean matched chip area.','',
        'The new small FP16 RTL outputs preserve the reference arithmetic exactly. Whole-model PPL under the implemented accumulation order and BF16 arithmetic are not evaluated. Therefore the defensible claim is lower required input service for the same conditional CC schedule, with verified small-tile arithmetic and measured standalone synthesis cost. Actual end-to-end acceleration remains open.','',
        '## Concurrent GPU work','',
        'A separate Qwen2.5-7B BF16 campaign is running on the existing A100 40GB VM. It compares seven conventional controls without gradient updates. Its dense development baselines are WikiText PPL 8.231315 and C4 PPL 12.523307; compressed PPL is pending. OPT-6.7B has not started because both existing A100 80GB zones returned stockout. See the [GPU campaign state](../scale_systolic_20261123/gpu_campaign.json) and [collected snapshots](../gcp_scale_matrix_20261123/).','',
        '## Reproduce and audit','',
        'Use the [frozen protocol](../../shared_feeder_20261123/PROTOCOL.md), [runner](../../shared_feeder_20261123/run.py), [RTL](../../../hardware/shared_candidate_feeder.sv), [cycle model](../../../hardware/shared_candidate_cost.py), [source manifest](launch.json), [weight audit](weight_audit.json), [RTL results](rtl.json), [synthesis records](synthesis.json) and [all cycle records](cycles.json). Original large endpoint tensors remain in the existing private archive. New outputs refuse to overwrite an earlier attempt.','',
        '```powershell',
        '& ./.venv-validation/Scripts/python.exe -B validation/shared_feeder_20261123/run.py --cache <new-build-cache> --out <new-result-directory> --endpoints <verified-lm-endpoint-cache>',
        '& ./.venv-validation/Scripts/python.exe -B -m pytest tests/test_shared_candidate_cost.py -q -p no:cacheprovider',
        '```','']
    (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    (OUT/'analysis.json').write_text(json.dumps(dict(slice=summary,report_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
