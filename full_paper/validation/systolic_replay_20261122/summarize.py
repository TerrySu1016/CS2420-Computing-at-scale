"""Build the English report and figure from completed, preserved simulator records."""
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'validation/results/systolic_replay_20261122'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    status=json.loads((OUT/'status.json').read_text())
    assert status['status']=='completed'
    launch=json.loads((OUT/'launch.json').read_text())
    for name, expected in launch['sources'].items():
        assert sha(ROOT/name)==sha(OUT/'source'/name)==expected
    rows=json.loads((OUT/'cycle_results.json').read_text())
    functional=json.loads((OUT/'functional.json').read_text())
    rtl=json.loads((OUT/'rtl.json').read_text())
    inputs=json.loads((OUT/'inputs.json').read_text())
    for name,value in inputs.items():
        # Original model path is relative to the workspace; all replay inputs are absolute.
        path=Path(value['path'])
        if not path.is_absolute(): path=ROOT/path
        assert sha(path)==value['sha256'], name
        if 'artifact' in value:
            assert sha(value['artifact']['path'])==value['artifact']['sha256'], name
    for item in rtl:
        assert item['status']=='passed' and item['expected'] in item['log']
        assert sha(item['vectors']['path'])==item['vectors']['sha256']
        for name,expected in item['sources'].items():
            assert sha(ROOT/name)==expected
    assert len(rows)==54 and len(functional['patches'])==97
    assert all(r['cold_cycles']==r['compute_cycles']+r['transport_cycles']+r['install_cycles'] for r in rows)
    assert all(r['cold_cycles']==r['fc1']['cold_cycles']+r['fc2']['cold_cycles'] for r in rows)
    assert len({r['endpoint'] for r in rows})==9
    def group(method,budget,band,batch):
        return [r for r in rows if r['method']==method and
                r['target_whole_model_mac_saving']==budget and
                r['config']['input_words']==band and r['batch']==batch]
    def average(method,budget,band,batch,key):
        values=[r[key] for r in group(method,budget,band,batch)]
        assert len(values)==(1 if method=='dense' else 2)
        return statistics.mean(values)
    table=[]
    for budget in [.05,.1]:
        for batch in [1,8]:
            for band in [64,128,256]:
                d=average('dense',0,band,batch,'cold_cycles')
                c=average('cc_wanda_ls',budget,band,batch,'cold_cycles')
                h=average('channel_wanda_ls',budget,band,batch,'cold_cycles')
                table.append(dict(budget=budget,batch=batch,words_per_clock=band,
                                  dense_cycles=d,cc_cycles=c,channel_cycles=h,
                                  cc_speedup=d/c,channel_speedup=d/h,cc_vs_channel=h/c))
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(1,2,figsize=(10.8,4.5),sharey=True)
    colors={.05:'#2463ad',.1:'#168365'}
    for ax,batch in zip(axes,[1,8]):
        for budget in [.05,.1]:
            subset=[r for r in table if r['budget']==budget and r['batch']==batch]
            for method,style,label in [('cc_speedup','-','CC + LS'),('channel_speedup','--','Channel + LS')]:
                ax.plot([r['words_per_clock'] for r in subset],[r[method] for r in subset],
                        style,marker='o' if method=='cc_speedup' else 's',color=colors[budget],
                        label=f'{label}, {budget:.0%} MAC target')
        ax.axhline(1,color='#555555',lw=1)
        ax.set_title(f'Batch {batch}: {197*batch} tokens per projection')
        ax.set_xticks([64,128,256]);ax.set_xlabel('Input service (32-bit words / clock)')
        ax.grid(alpha=.18);ax.set_ylim(.75,1.23)
    axes[0].set_ylabel('Conditional FFN cycle ratio (dense / candidate)')
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=2,frameon=False)
    fig.suptitle('Packing gains depend on input service',fontsize=14)
    fig.tight_layout(rect=[0,.14,1,.94])
    fig.savefig(OUT/'cycle_boundary.png',dpi=180)
    plt.close(fig)
    quality=[]
    for budget in [.05,.1]:
        c=average('cc_wanda_ls',budget,128,1,'existing_fp32_accuracy')*100
        h=average('channel_wanda_ls',budget,128,1,'existing_fp32_accuracy')*100
        quality.append(f'| {budget:.0%} | {c:.4f}% | {h:.4f}% | {c-h:+.4f} pp |')
    lines=[]
    for r in table:
        lines.append(f"| {r['budget']:.0%} | {r['batch']} | {r['words_per_clock']} | "
                     f"{r['dense_cycles']/1e6:.3f} | {r['cc_cycles']/1e6:.3f} | "
                     f"{r['cc_speedup']:.3f}x | {r['channel_speedup']:.3f}x |")
    example=next(r for r in table if r['budget']==.1 and r['batch']==1 and r['words_per_clock']==256)
    narrow=next(r for r in table if r['budget']==.1 and r['batch']==8 and r['words_per_clock']==128)
    full=functional['full_projection']
    outputs=sum(c['checked_fp32_outputs'] for r in rtl for c in r['cases'])
    words=sum(c['checked_forwarded_fp16_words'] for r in rtl for c in r['cases'])
    report=f'''# Systolic simulation of one shot Transformer column combining

The saved DeiT weights execute correctly through a clocked CC array model and
an 8 by 4 RTL tile. Whether packing reduces modeled execution time depends on
the input interface. At the original 10% whole-model MAC-saving target, batch
one and 256 input words per clock, CC reduces the modeled cold cycles of the
twelve FFN pairs by {(1-1/example['cc_speedup'])*100:.2f}% ({example['cc_speedup']:.3f}x).
At batch eight and 128 words per clock, it instead takes
{(1/narrow['cc_speedup']-1)*100:.2f}% more cycles than dense.

These are conditional FFN cycle counts under an explicit microarchitecture
contract, not measured chip latency or complete-model acceleration. A Python
simulator's host execution time is not an accelerator performance result.

## Functional evidence

- All nine model endpoints and 54 hardware/workload configurations completed.
- All 97 real-weight patches pass clocked activation/partial-sum link replay.
- One complete 768 by 3072 FC2 projection, compressed to 2104 physical columns,
  passes across {full['tiles']} tiles on four saved calibration samples:
  {full['outputs']} outputs, maximum FP64 absolute difference
  {full['max_absolute_error']:.3g} against independent matrix multiplication.
- Icarus Verilog executes 18 real-data configurations of the existing 8 by 4
  HardFloat array: **{outputs} FP32 outputs and {words} forwarded FP16 words pass
  bit for bit** against the independent integer FMA oracle. Two chained tiles
  per endpoint exercise nonzero partial sums, reconfiguration and issue bubbles.
- The RTL smoke test casts its sample inputs and weights to FP16 with FP32
  accumulation. It does not establish the accuracy of a fully FP16 model.
  The mathematical replay instead preserves the saved FP32 values in FP64
  arithmetic to isolate mapping from rounding differences.

## Cycle comparisons

Ratios are dense cycles divided by candidate cycles; values above one favor
the candidate. Each row averages the two fixed calibration-seed cycle counts.
Both methods receive the SAME interface bandwidth within a row. Budget labels
refer to the parent experiment's whole-model static MACs. Timing covers FC1
and FC2 only, and includes serialized tile loading and installation.

| Original MAC target | Batch | Input words/clock | Dense million cycles | CC million cycles | CC ratio | Channel ratio |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(lines)}

![Conditional cycle ratios across input-service budgets](./cycle_boundary.png)

The 10% configuration uses 288 dense FC1/FC2 tiles per layer, 246 CC tiles,
and 252 compact-channel tiles on this 128-square array. Both modified models
save the same useful MAC count because the channel baseline also removes FC1
output rows. Their tile counts and input-demand calendars differ.

CC does not eliminate the original FC2 activation inputs: both candidates of
a merged pair are still delivered. With long token streams, 128-word service
requires bubbles in many CC tiles. A 256-word interface supports one-token-per-
clock issue even with two candidates per physical column. This observation is
specific to the frozen periodic scheduler; a better scheduler or buffering
scheme could change the boundary and must be evaluated separately.

## Relation to classification accuracy

The earlier 8000-image FP32 evaluation is reused, not rerun or claimed as an
RTL classification evaluation. Dense top-1 accuracy is 70.925%.

| Original MAC target | CC plus LS | Channel plus LS | CC advantage |
|---|---:|---:|---:|
{chr(10).join(quality)}

At the 10% target with the 256-word interface and batch one, CC is only
{example['cc_vs_channel']:.4f}x faster in modeled cycles than the work-matched
channel control. The permitted CC clock-period increase before losing that
cycle advantage is just {(example['cc_vs_channel']-1)*100:.2f}%, assuming every
other cost stays equal. Selector area and a real memory system could reverse
the comparison. Equal PE count and assumed clock rate do not establish equal
area, equal power, equal achieved frequency, or an equal-accuracy frontier.

## What the array model includes

One 128 by 128 stationary-weight array; full padded edge tiles; one modeled
MAC and one link hop per clock; explicit periodic token calendars constrained
by activation and partial-sum ports; serialized FP32 weight/metadata transport;
128 configuration-installation clocks per tile; pipeline fill and drain; and
all FC1 plus FC2 projections. CC metadata charges PE selectors, group arities
and original-input indices. Channel weights are compacted offline and its FC1
emits compact activations, so its FC2 does not pay an artificial gather cost.

The input interfaces are ideal independently banked on-chip services. The
model does not instantiate SRAM banks, address-conflict resolution, off-chip
memory, host transfers or physical routing. Nonlinear operations, attention,
patch embedding and classification heads are outside the timing scope. The
FP32 cost model is not physically characterized by the FP16/FP32 RTL smoke test.
No absolute frequency, joules or silicon area is inferred from these runs.

## Next hardware validation

The decisive extension is an integrated array with a concrete banked input
buffer and configuration controller, followed by timing and area measurement
or FPGA deployment. Start from the validated data traces and preserve both
dense/channel and CC controls. Confirm the intended arithmetic precision on
the complete model before combining accuracy and hardware claims. Preserve
slowdowns as evidence rather than assuming that fewer MACs guarantee speed.

## Reproduction and evidence

- [Frozen protocol](../../systolic_replay_20261122/PROTOCOL.md)
- [Runner](../../systolic_replay_20261122/run.py)
- [Cycle model and RTL trace generator](../../../hardware/cc_systolic_replay.py)
- [All cycle records](./cycle_results.json), [functional replay](./functional.json),
  [RTL checks and source identities](./rtl.json), [input identities](./inputs.json)
- [Parent accuracy experiment](../vision_cc_20261122/REPORT.md)
- [Launch and frozen source hashes](./launch.json), [completion](./status.json)

Run the Python runner with `--artifacts` pointing to the parent saved tensor
directory and `--cache` pointing to a scratch directory with space for RTL
executables. On Windows it invokes Icarus Verilog in the Ubuntu WSL distribution.
The existing Berkeley HardFloat source is required. Use a new `--out` for a
new attempt; completed or failed launch directories are preserved.
'''
    (OUT/'REPORT.md').write_text(report,encoding='utf-8')
    audit=dict(configurations=len(rows),model_endpoints=9,clocked_patches=len(functional['patches']),
               full_projection_outputs=full['outputs'],rtl_checked_outputs=outputs,
               rtl_checked_forwarded_words=words,source_and_input_hashes_verified=True,
               analysis_sha256=sha(__file__),aggregates=table,
               result_sha256={name:sha(OUT/name) for name in ['cycle_results.json','functional.json','rtl.json',
                                                            'inputs.json','REPORT.md','cycle_boundary.png']})
    (OUT/'analysis.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in audit.items() if k not in ['aggregates','result_sha256']},indent=2))


if __name__=='__main__':
    main()
