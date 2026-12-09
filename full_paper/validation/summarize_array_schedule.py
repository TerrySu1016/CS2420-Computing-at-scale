"""Report the tested schedule boundary without claiming measured speedup."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from validation.prepare_phase3 import digest

data = json.loads((ROOT/'validation/results/array_schedule.json').read_text())
for path, sha in data['source_sha256'].items(): assert digest(ROOT/path) == sha, path
records = {(r['mode'],r['tokens'],r['input_words_per_cycle']):r for r in data['records']}
rows = []
for tokens in [1,16,128,2048]:
    for bw in [64,128,256]:
        cc = records['cc',tokens,bw]['serial_preload_linear_cycles']
        graph = records['graph_kl',tokens,bw]['serial_preload_linear_cycles']
        dense = records['dense',tokens,bw]['serial_preload_linear_cycles']
        rows.append({'tokens':tokens,'input_words_per_cycle':bw,'cc_to_graph_cycle_ratio':cc/graph,
                     'cc_to_dense_cycle_ratio':cc/dense,'break_even_extra_area_fraction':graph/cc-1,
                     'conditional_macro_area_times_cycle_ratio':1.02105924*cc/graph})
out = ROOT/'validation/figures/array_schedule'; out.mkdir(parents=True,exist_ok=True)
fig, axes = plt.subplots(1,2,figsize=(11,4.3),sharey=True)
for tokens, label in [(1,'1 token'),(16,'16 tokens'),(128,'128 tokens'),(2048,'2048 tokens')]:
    values = [r for r in rows if r['tokens']==tokens]
    for ax, key in zip(axes,['cc_to_graph_cycle_ratio','conditional_macro_area_times_cycle_ratio']):
        ax.plot([r['input_words_per_cycle'] for r in values],[r[key] for r in values],marker='o',label=label)
for ax in axes:
    ax.axhline(1,color='black',ls='--',lw=.9); ax.set_xticks([64,128,256]); ax.grid(alpha=.2)
    ax.set_xlabel('Ideal input-store bandwidth (16-bit words/cycle)')
axes[0].set_ylabel('CC / area-budget graph control (lower is better)')
axes[0].set_title('Logical linear-schedule cycles')
axes[1].set_title('Sensitivity: prior macro area ratio x cycles')
axes[0].legend(fontsize=8)
fig.suptitle('Input delivery can erase the static tile-count advantage',fontsize=13)
fig.text(.5,.01,'128 x 128 weight-stationary model; serial preload; omitted full-array area and nonlinears.',ha='center',fontsize=9)
fig.tight_layout(rect=[0,.05,1,.95]); fig.savefig(out/'bandwidth_boundary.png',dpi=180); fig.savefig(out/'bandwidth_boundary.svg'); plt.close(fig)
table=['| Tokens | Input words/cycle | CC / graph cycles | CC / dense cycles | Maximum extra area for break-even |',
       '|---:|---:|---:|---:|---:|']
for r in rows:
    table.append(f"| {r['tokens']} | {r['input_words_per_cycle']} | {r['cc_to_graph_cycle_ratio']:.4f} | {r['cc_to_dense_cycle_ratio']:.4f} | {100*r['break_even_extra_area_fraction']:.2f}% |")
text='''# Executable array-schedule boundary

The static tile-count advantage does not establish a latency advantage. In a
declared weight-stationary schedule, input delivery can erase it. This result
narrows the research claim; it does not demonstrate a physical processor.

## Verified execution

Eleven targeted tests passed. Twelve clocked actual-weight subtiles, from the
first block's Q/K/output/FC2 matrices at three bandwidths, matched independent
FP64 sparse matrix multiplication with maximum absolute error below 1e-10.
The simulator checks token alignment and port demand every cycle. The sweep
covers 48 model/stream/bandwidth scenarios and all 72 decoder linear operators
plus the vocabulary head. Masks/groups remain fixed during recovery, so the
schedule applies to every endpoint in the diverse-data study.

The full sweep uses the same schedule equations; it is not a simulation of all
full-model floating-point operations. One logical scalar MAC per cycle is an
assumption. Physical FP16/FMA timing, input banking, clock trees, routing and
whole-array area remain unmeasured.

## Results

Both graph allocations have the same aggregate schedule cost here: their
width totals are equal and fit the same row/column grid. Their quality need
not be equal. CC has 6,246 static-linear tiles, versus 6,366 for these graph
controls and 7,542 for dense.

'''+ '\n'.join(table)+'''

At 2,048 tokens and 128 words/cycle, CC needs **20.83% more logical linear
schedule cycles than graph** and **1.99% more than dense**, despite using fewer
tiles. Some packed tiles must insert bubbles because two candidate inputs
share a physical column. At 256 words/cycle all packed tiles sustain II=1;
CC then uses **1.80% fewer cycles than graph**. That small cycle advantage
tolerates only **1.83% extra area** under an area-times-cycles objective.
The earlier measured bank-macro premium was 2.106%; applying it as a sensitivity
parameter already removes this particular equal-static-cost advantage.

For a single token, skew and fill/drain dominate and the considered input
bandwidths do not bind. CC saves 1.34% of logical cycles versus graph in the
serial-preload scenario, tolerating only 1.36% extra area. This is not an
autoregressive end-to-end throughput measurement.

## Implication for the main result

An equal-static-tile quality advantage remains meaningful, but the main paper
must also compare **at matched quality under an explicit execution model**.
If graph needs materially more tiles to reach the CC quality, the resulting
schedule margin could exceed the selection/broadcast cost. The current equal
static-cost pair alone does not show that. Do not claim net acceleration from
these numbers or reuse the bank-macro area as a full-array estimate.

The serial-preload scenario charges weight, selector and map transfer. An ideal
double-buffer overlap lower bound is present in the raw records; its buffer
area and implementation are not established. Cross-tile activation reuse,
bank conflicts, nonlinear work and dynamic attention may change the boundary.
The cost is a feasible constant-issue schedule, not a proof of optimal cycles.

## Evidence

- [Declared contract and primary dataflow source](ARRAY_SCHEDULE_PROTOCOL.md)
- [Clocked simulator](../hardware/weight_stationary_schedule.py)
- [Raw checks and 48 scenarios](results/array_schedule.json)
- [Compact numerical summary](results/array_schedule_summary.json)
- [Bandwidth plot](figures/array_schedule/bandwidth_boundary.png)
- [Diverse recovery protocol](DIVERSE_RECOVERY_PROTOCOL.md)
'''
(ROOT/'validation/ARRAY_SCHEDULE_REPORT.md').write_text(text,encoding='utf8')
(ROOT/'validation/results/array_schedule_summary.json').write_text(json.dumps({'raw_sha256':digest(ROOT/'validation/results/array_schedule.json'),'rows':rows},indent=2)+'\n')
print('Schedule boundary report and figure complete.')
