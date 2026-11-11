# Executable array-schedule boundary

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

| Tokens | Input words/cycle | CC / graph cycles | CC / dense cycles | Maximum extra area for break-even |
|---:|---:|---:|---:|---:|
| 1 | 64 | 0.9866 | 0.8328 | 1.36% |
| 1 | 128 | 0.9866 | 0.8328 | 1.36% |
| 1 | 256 | 0.9866 | 0.8328 | 1.36% |
| 16 | 64 | 0.9864 | 0.8326 | 1.38% |
| 16 | 128 | 0.9864 | 0.8326 | 1.38% |
| 16 | 256 | 0.9864 | 0.8326 | 1.38% |
| 128 | 64 | 1.0775 | 0.9094 | -7.19% |
| 128 | 128 | 1.0522 | 0.8881 | -4.96% |
| 128 | 256 | 0.9853 | 0.8316 | 1.50% |
| 2048 | 64 | 1.1949 | 1.0086 | -16.31% |
| 2048 | 128 | 1.2083 | 1.0199 | -17.24% |
| 2048 | 256 | 0.9820 | 0.8289 | 1.83% |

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
