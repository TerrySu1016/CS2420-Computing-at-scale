"""Summarize every frozen LM schedule point without selecting only wins."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/lm_systolic_20261122'
PARENT=ROOT/'validation/results/gcp_replication_20261121k'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    status=json.loads((OUT/'status.json').read_text())
    assert status['status']=='completed'
    launch=json.loads((OUT/'launch.json').read_text())
    for name,value in launch['source_sha256'].items():
        assert sha(ROOT/name)==value
        assert sha(OUT/'source'/name)==value
    assert sha(PARENT/'summary.json')==launch['parent_summary_sha256']
    cycles=json.loads((OUT/'cycles.json').read_text())
    functional=json.loads((OUT/'functional.json').read_text())
    rtl=json.loads((OUT/'rtl.json').read_text())
    assert len(cycles)==72 and len(functional)==48
    assert all(r['bit_exact_weight_roundtrip'] for r in functional)
    assert all(r['status']=='passed' for r in rtl)
    index={(r['seed'],r['method'],r['tokens'],r['config']['input_words']):r for r in cycles}
    def row(method,tokens=2048,ports=256,seed=23):
        return index[seed,method,tokens,ports]
    # Counts are a deterministic architecture calculation, not 72 measurements.
    for tokens in (1,128,2048):
        for ports in (64,128,256):
            for method in ('dense','nm_ria_lsa_ls','channel_obs_w8_ls','channel_obs_w16_ls'):
                assert row(method,tokens,ports,23)['cold_cycles']==row(method,tokens,ports,37)['cold_cycles']
    names={'dense':'Dense','nm_ria_lsa_ls':'CC + LS','channel_obs_w8_ls':'Channel 87.5% + LS',
           'channel_obs_w16_ls':'Channel 93.75% + LS'}
    lines=['# OPT 1.3B quality and systolic cycle assessment','',
        'The frozen one-shot CC endpoints retain measured model quality and reduce simulated linear-operator cycles when the assumed input service is wide enough. With 256 FP16 on-chip input words per cycle, cycles fall by 6.74-7.11% versus dense across the three fixed workloads. At 128 words/cycle and 2048 tokens, they instead rise by 11.71%. This is conditional architectural evidence, not measured end-to-end acceleration.','',
        'The quality results and simulated shapes refer to the same two saved OPT-1.3B endpoints. All 48 FC2 weight files were downloaded from the existing private archive, checked against their recorded hashes, and reconstructed bit for bit from the actual learned three-of-four supports. No masks, weights, data splits or quality thresholds were changed. No new training or GPU job was run.','',
        '## Measured quality','',
        'These PPL values are reused from the [completed GPU replication](../gcp_replication_20261121k/REPORT.md). They were evaluated with FP16 model weights and dense GEMM. PPL has not been reevaluated using the full hardware accumulation order.','',
        '| Seed | Method | C4 PPL | C4 change | WikiText PPL | WikiText change | Both within +5% |',
        '|---:|---|---:|---:|---:|---:|---|']
    for seed in (23,37):
        for method,name in names.items():
            q=row(method,seed=seed)['measured_gpu_ppl']
            a,b=q['c4_confirmation'],q['wikitext_test']
            lines.append(f"| {seed} | {name} | {a['ppl']:.4f} | {100*(a['relative_to_dense']-1):+.3f}% | {b['ppl']:.4f} | {100*(b['relative_to_dense']-1):+.3f}% | {'Yes' if a['passed_5_percent'] and b['passed_5_percent'] else 'No'} |")
    lines += ['', 'C4 uses 64 fresh, length-filtered official validation documents. WikiText is a reused secondary test. Two calibration seeds do not establish a universal quality guarantee; lower observed WikiText PPL is not evidence of improved general language ability.','',
        '## Complete cycle sweep','',
        'The model uses a 128 x 128 weight-stationary array with identical PE count and assumed clock for every method. It includes all Q/K/V/output linear projections, both FFN matrices, and the full vocabulary projection at every token. Cold tile transport, selector/address metadata, installation, padded tails, fill/drain and finite input service are included. Attention QK/AV, other non-linear operations and off-chip memory are excluded. A token count of one here is a linear-workload point, not a complete decode benchmark.','',
        '| Tokens per projection | Input words/cycle | Dense cycles | CC cycles | CC cycle change | CC vs dense speed ratio |',
        '|---:|---:|---:|---:|---:|---:|']
    for tokens in (1,128,2048):
        for ports in (64,128,256):
            r=row('nm_ria_lsa_ls',tokens,ports);d=row('dense',tokens,ports)
            ratio=r['cold_cycle_ratio_to_dense']
            lines.append(f"| {tokens} | {ports} | {d['cold_cycles']:,} | {r['cold_cycles']:,} | {100*(ratio-1):+.3f}% | {1/ratio:.4f}x |")
    lines += ['', 'Both seeds have the same operator shapes and cycle counts; repeated rows are not independent timing measurements. The [raw data](cycles.json) retains all 72 seed/method/workload records.','',
        '![Conditional linear cycle change across input interfaces](cycle_boundary.png)','',
        '## Why bandwidth changes the result','',
        'Each original four-input group retains three weights. The corresponding physical lanes choose between `(x0,x1)`, `(x1,x2)` and `(x2,x3)`. A 128-column tile holds 42 complete groups, or 126 useful lanes. The existing independent two-choice lanes consume up to 252 input word deliveries each steady-state cycle. Repeated candidates are charged again; the model does not assume a new shared four-word frontend.','',
        'With the 256-word input interface, all these lanes can accept a token each cycle. At 128 words, long token streams require a two-cycle issue interval. Fewer tiles then fail to offset the slower input service. At one token, the stream never reaches steady state, and cold weight loading and array traversal dominate.','',
        'Input words mean 16-bit **on-chip** deliveries, not GCP GPU or HBM bandwidth. The current model assumes conflict-free indexed reads. It has not implemented the SRAM banks or routing that would supply 252 values to the tile. Sharing the four original inputs could reduce duplicate delivery, but would be a different hardware design requiring its own schedule and physical validation.','',
        '## Fair channel comparison','',
        '| Method | Linear MAC saving | Linear tile saving | Cycle change at 2048 tokens / 256 words |',
        '|---|---:|---:|---:|']
    dense=row('dense')
    for method,name in names.items():
        r=row(method)
        lines.append(f"| {name} | {100*(1-r['useful_macs']/dense['useful_macs']):.3f}% | {100*(1-r['tile_count']/dense['tile_count']):.3f}% | {100*(r['cold_cycle_ratio_to_dense']-1):+.3f}% |")
    cc=row('nm_ria_lsa_ls')
    lines += ['',
        f"CC needs {100*(cc['cold_cycle_ratio_to_matched_channel']-1):.3f}% more cycles than the equal-static-work 87.5% channel control at this workload, but that control fails the +5% PPL gate on both datasets for both seeds. The 93.75% channel control costs fewer selectors and retains more channels; CC uses {100*(1-cc['cold_cycle_ratio_to_wider_channel']):.3f}% fewer cycles at this workload. That wider control passes both PPL gates for seed 23 but fails the WikiText gate for seed 37. It is not a uniformly quality-matched passing comparator.",'',
        'Channel pruning receives savings from both FC1 and FC2. CC only compresses FC2. This explains why 25% fewer FC2 weights become 7.679% fewer useful linear MACs, rather than 25% less model computation. Full-group tile boundaries further reduce the tile saving.','',
        '## Packing and RTL validation','',
        '- All 48 actual FP16 FC2 weight files and masks pass the stored endpoint/tensor SHA-256 checks and bit-exact reconstruction.',
        '- All 48 learned-group patches pass three chained clocked 8 x 4 tile replays on four fixed synthetic FP16 input vectors each.',
        f"- Full mathematical FC2 packing checks cover {sum(r.get('full_fc2_math_checked_outputs',0) for r in functional):,} outputs across layer zero of both seeds, without claiming full-array cycle execution.",
        f"- Icarus Verilog checks {sum(c['checked_fp32_outputs'] for r in rtl for c in r['cases']):,} FP32 outputs against the independent exact FP16/FP32 FMA oracle, including a direct-path control. All pass.",
        '- These probes validate mapping, accumulation links and the small tile arithmetic. They do not substitute for full-model PPL under hardware arithmetic or a physically timed 128 x 128 implementation.','',
        '## What can be claimed','',
        '> On two frozen OPT-1.3B calibration endpoints, established one-shot three-of-four CC with LS keeps C4 perplexity within 0.42% of dense. Mapping those exact supports to independent two-choice systolic lanes yields 6.74-7.11% fewer simulated linear-operator cycles under the declared 256-word input service and common-clock assumptions. Narrower input service can reverse the gain.','',
        f"For the 2048-token, 256-word point, CC could tolerate at most a {100*(1/cc['cold_cycle_ratio_to_dense']-1):.3f}% longer clock period versus dense before this linear-latency benefit vanishes. The corresponding headroom versus the wider channel control is {100*(1/cc['cold_cycle_ratio_to_wider_channel']-1):.3f}%. Extra SRAM/routing cost and whole-chip area remain unmeasured; component area from a different frontend must not be applied to this layout.",'',
        'The next decisive test is the input fabric and physically achievable clock for this format, followed by a model-quality check using the implemented numerical path. GPU hardware cannot validate the selector routing, and this simulation alone cannot guarantee actual latency, energy or equal-area advantage.','',
        '## Reproduction and evidence','',
        'See the [fixed protocol](../../lm_systolic_20261122/PROTOCOL.md), [runner](../../lm_systolic_20261122/run.py), [cycle model](../../../hardware/lm_cc_systolic.py), [functional audit](functional.json), [RTL evidence](rtl.json), [unit checks](tests.xml) and [source manifest](launch.json). The source snapshot is stored alongside the results. Large original endpoint tensors remain in their existing private GCS location and in the local C-drive cache.','',
        '```powershell',
        '& ./.venv-validation/Scripts/python.exe -B validation/lm_systolic_20261122/run.py --cache C:/Users/86138/AppData/Local/cc-research-cache/lm-systolic-20261122 --out <new-output-directory>',
        '& ./.venv-validation/Scripts/python.exe -B -m pytest tests/test_lm_cc_systolic.py tests/test_cc_systolic_replay.py -q -p no:cacheprovider',
        '```','']
    (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8.2,4.8),layout='constrained')
    colors=['#2166ac','#d08318','#b2182b']
    for tokens,color in zip((1,128,2048),colors):
        ys=[100*(row('nm_ria_lsa_ls',tokens,p)['cold_cycle_ratio_to_dense']-1) for p in (64,128,256)]
        ax.plot([64,128,256],ys,marker='o',linewidth=2,color=color,label=f'{tokens:,} tokens / projection')
    ax.axhline(0,color='#555555',linewidth=1)
    ax.set(xticks=[64,128,256],xlabel='On-chip FP16 input words per cycle',
           ylabel='CC linear cycles relative to dense (%)',
           title='OPT-1.3B: input service can reverse the cycle benefit')
    ax.grid(alpha=.2);ax.legend(frameon=False)
    fig.text(.5,-.01,'128 x 128 array; cold serial tile phases; common clock assumed. End-to-end latency excluded.',
             ha='center',fontsize=9)
    fig.savefig(OUT/'cycle_boundary.png',dpi=160,bbox_inches='tight');plt.close(fig)
    analysis=dict(status='completed',cycle_records=len(cycles),audited_layers=len(functional),
                  quality_source='existing GPU replication; full hardware PPL not evaluated',
                  code_sha256=sha(Path(__file__)),
                  evidence_sha256={name:sha(OUT/name) for name in ['cycles.json','functional.json','rtl.json','REPORT.md','cycle_boundary.png','tests.xml']})
    (OUT/'analysis.json').write_text(json.dumps(analysis,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(analysis,indent=2))


if __name__=='__main__':
    main()
