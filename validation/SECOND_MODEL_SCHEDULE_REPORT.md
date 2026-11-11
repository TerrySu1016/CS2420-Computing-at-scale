# OPT-350M quality-matched input-service boundary

This study attaches a specified execution schedule to the existing three-seed
development frontier. It adds no fresh quality measurements. The original
GPU masks were reconstructed and checked byte-for-byte before using their
group layouts. All nine graph budgets, including the previous adaptive 93%,
93.5% and 94% bracket, are included. Adverse seeds are retained.

| PPL limit | Tokens | Input words/cycle | CC retention | Graph retention | CC / graph cycles | Allowed extra area x clock cost |
|---|---:|---:|---:|---:|---:|---:|
| +5% | 1 | 64 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +5% | 1 | 128 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +5% | 1 | 256 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +5% | 2,048 | 64 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +5% | 2,048 | 128 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +5% | 2,048 | 256 | 100.0% | 100.0% | 1.00000 | 0.000% |
| +10% | 1 | 64 | 90.0% | 93.5% | 0.96821 | 3.283% |
| +10% | 1 | 128 | 90.0% | 93.5% | 0.96821 | 3.283% |
| +10% | 1 | 256 | 90.0% | 93.5% | 0.96821 | 3.283% |
| +10% | 2,048 | 64 | 100.0% | 93.5% | 1.06360 | -5.980% |
| +10% | 2,048 | 128 | 100.0% | 93.5% | 1.06360 | -5.980% |
| +10% | 2,048 | 256 | 90.0% | 93.5% | 0.96570 | 3.552% |

## Reading the result

Retention refers to nominal decoder-linear tile budget. Both embedding
projections and the vocabulary output head are counted in cycles. Every seed
must pass both WikiText and C4 development quality limits; 100% is the dense
fallback. Selection uses the smallest worst-seed cycle cost on the measured
grid. It assumes neither monotonic quality nor an optimal continuous frontier.

The final column is `graph_cycles / cc_cycles - 1`. A positive number is the
maximum additional multiplicative area-times-clock-period cost permitted by
this conditional cycle comparison. A negative number means CC is slower
already. When CC selects dense fallback, no CC selector overhead applies.
This is an area-delay interpretation, not energy or independently fixed area
and latency budgets. Equal throughput per unit area also needs scalable
replication and bandwidth assumptions that have not been measured.

The cycle model assumes serial weight/input phases, an ideal bank-conflict-free
store, no cross-tile activation reuse and a scalar MAC/link advance per cycle.
It omits dynamic attention and nonlinear execution. The comparison currently
uses FFN graph controls; stronger head/FFN or SliceGPT controls may change the
quality frontier. Small-macro overheads do not establish a full-array cost.
Read this as an explicit feasibility boundary, not measured GPU/chip speed.

The first attempt stopped before scheduling because the historical archive
also held a seed-0 75% graph point outside the declared grid. The preserved
extension corrects filtering only. All historical quality outcomes remain.

- [Protocol](SECOND_MODEL_SCHEDULE_PROTOCOL.md)
- [Filtering correction](SECOND_MODEL_SCHEDULE_EXTENSION.md)
- [Exact mask and cycle evidence](results/second_model_schedule_v2.json)
- [Complete frontier calculations](results/second_model_schedule_summary.json)
- [Figure](figures/second_model_schedule/quality_matched_boundary.png)
- [Connected-macro validation protocol](../hardware/WS_TILE_PROTOCOL.md)
