# What the cost screen does and does not establish

This note states the interpretation before the B/C/D model-quality results.
It adds no favorable measurement or changed quality threshold.

## Measured and modeled quantities

The circuit experiments measure standard-cell area after placement and
global-route repair, setup slack at a common 10 ns target, and electrical
violations. They validate arithmetic behavior in RTL and mapped netlists.
They do not measure power, SRAM, clock-tree synthesis, detailed-route/DRC,
silicon, or a complete systolic array.

Before the first completed new 32-receiver physical result, the flow was
refined to exclude only the unbuffered ideal clock from routing; assertions
reject skipping any data net. All eight cases use the same refinement.
Physical clock wires, clock buffering, skew and their congestion/area effects
are therefore explicitly unmeasured. The incomplete first all-net invocation
is retained. See [the physical-flow protocol](../hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md).

That tall 146 by 4,424 um direct baseline subsequently failed global routing
with congestion. Its failed record and log are retained. The final common
reference is a wider 284 by 2,216 um receiver-bank macro, using the same 25%
nominal synthesis-area density rule and otherwise identical physical settings.
This change was declared before any packed-circuit physical outcome or D
quality evaluation. It is not evidence that a tall systolic column or a full
array can route. See [the wider-bank protocol](../hardware/SELECTION_BANK_LAYOUT_PROTOCOL.md).

For each static weight matrix with deployed shape m by n, the numerical
compiler counts `ceil(m/128) * ceil(n/128)` tiles. CC uses its packed group
count as n. Producer compaction changes the actual FC1 output dimension.
Channel pruning physically narrows both coupled FFN matrices. The unchanged
vocabulary output matrix and any input/output embedding projections are
included. Embedding lookup is not counted as a dense matrix multiplication.

Dense static-linear counts from the model dimensions are:

| Model | Decoder-block tiles | Other static-linear tiles | Total |
|---|---:|---:|---:|
| OPT-125M | 5,184 | 2,358 | 7,542 |
| OPT-350M | 18,432 | 1,636 | 20,068 |
| OPT-1.3B | 73,728 | 6,288 | 80,016 |

These counts omit the input-dependent attention QK and AV products, softmax,
normalization, nonlinearities, memory traffic and scheduling stalls. They
are all static-linear work, not all Transformer operations. The untouched
head alone already makes nominal decoder-block pruning and total-linear
pruning different quantities.

The model configurations also differ beyond parameter count: OPT-125M and
OPT-1.3B have `do_layer_norm_before=true`, whereas OPT-350M has it false and
uses a 512-dimensional embedding projection with 1,024-dimensional hidden
states. A trend across these checkpoints does not isolate model size from
normalization, projection architecture or pretraining differences.

## Global area-adjusted work

Let W be compiled static-linear tile work and a be the measured macro area
relative to the strongest eligible direct-input control. The screen uses
`C = a * W`. D constrains C, while keeping weight/metadata storage as a
separate quantity. It never adds areas, bits and tile counts as though they
had common units.

This product is a screening proxy under equal clock, ready inputs and ideal
throughput scaling with provisioned arithmetic. It can be read as an
area-times-work objective. It is not a physically demonstrated equal-die-size
accelerator: actual array replication is integral, array dimensions affect
tiling, and a full schedule has not been implemented. Report lower C as a
conditional cost advantage, not measured acceleration or energy savings.

The most flexible selected architecture is provisioned for the whole model.
Dense or graph-pruned layers still use hardware containing those selectors.
An architecture with minimum sharing g can execute masks with k >= g, but
the current model charges g-granularity selector storage even for repeated
logical selections. No unimplemented selector decoder or free FC2 output
permutation is credited.

## Break-even margin and omitted work

For a direct graph baseline with work G and a packed candidate with work P,
the static-linear product favors packing exactly when `a < G/P`. Thus
`G/P - 1` is the maximum tolerated area overhead for that tested quality pair.
A lower PPL at the same W does not by itself establish this condition at
matched quality; each method's quality-constrained frontier must be measured.

If U units of additional unchanged work also occupy the provisioned hardware,
the corresponding screen is `a * (P + U)` versus `G + U`. For a > 1, a
positive initial advantage survives only while:

`U < (G - a*P) / (a - 1)`.

If the numerator is nonpositive, the candidate fails even with U = 0.
This expression is a sensitivity bound, not a measurement of the omitted
attention or memory cost. It illustrates why small static-linear margins
need more execution evidence. Independent memory or host bottlenecks require
a real latency/throughput model rather than insertion of arbitrary tile units.

## Safe conclusions

The experiments can establish which tested masks preserve held-out quality,
which circuit implementations satisfy the stated constraints, and which
tested candidates have lower modeled static-linear cost. They cannot yet
establish a universal Transformer-over-CNN advantage, a scaling law from three
OPT checkpoints, or an end-to-end chip/GPU speedup. Recovery results explicitly
use gradients; calibration plus LS results do not use gradient retraining.

The input-recoding control uses the standard identity `f(x[s]) = f(x)[s]`
for deterministic conversion f. Its value is an implementation control and
measured cost effect, not a new sparse format or a new mathematical identity.
