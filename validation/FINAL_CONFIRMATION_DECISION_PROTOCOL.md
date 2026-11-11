# Final confirmation decision rules

Written before any independent calibration is constructed or reserved model
prediction is read. This document implements the existing
[main-result gates](PAPER_MAIN_RESULT_GATES.md), retaining the +10% dense-PPL
limit. It does not guarantee a positive result or publication.

## Select once, from complete development evidence

Complete both lower-budget grids, all declared seeds, real-constructor replay,
the ten certified circuits, and both service sensitivities first. Select the
batch-OBS budget with the lowest worst-seed area-times-cycle cost among its
quality-eligible development points at short prefill: 128 tokens and 256
FP16 input words per clock. This workload was favorable in earlier development
and is intentionally the primary opportunity case, not an unbiased average
workload. Keep all twelve workload cases in the final report.

For each model, include every strong direct method/budget family that wins any
of those twelve development workloads. This prevents dropping a stronger
long-context comparator. Freeze each family, all new construction seeds 5/6/7,
all numerical settings, zero recovery updates, all hardware choices, every
contrast and the main cost pairs before constructing new calibration state.
Use one dense reference per model. The actual final endpoint list and circuit
IDs belong in the content-addressed selection and main launch.

Do not choose a replacement budget after reading independent scores. More
development iterations require a genuinely new confirmation pool and an
explicit subsequent study; the current reserved pool cannot become unseen
again. Failure to pass a gate remains a reported result.

## Quality and uncertainty

On reserved C4, estimate paired per-document NLL differences and the implied
PPL ratios, reporting each fixed pipeline separately. For a quality-eligible
main endpoint family, require all three point ratios to dense to be at most
1.10 and the Bonferroni family-wise 95% interval upper endpoint of the
conditional three-pipeline average to be at most 1.10. The eligibility family
contains every non-dense family versus dense on both models. Unavailable
members remain in the multiplicity count.

Separately compare CC with every frozen direct family. Ratios below one favor
CC; a quality-superiority claim requires all three ratios below one and the
family-wise interval upper endpoint below one. Always show the two-sided
interval, including when it is unfavorable or inconclusive. This is not
population-level inference over random compression seeds.

Evaluate standard WikiText-2 test and official C4 validation after reserved
C4, with the pinned loaders. Report their point estimates and +10% checks.
These standard concatenated windows do not receive an independent-document
bootstrap interval. The reserved C4 pool was sampled from the cached training
shard and was excluded from all project calibration, recovery and tuning;
it is not official C4 validation. State that distinction in the paper.

## Downstream tasks

Run full PIQA, HellaSwag and ARC-Easy with the pinned zero-example prompts.
Primary metrics are PIQA raw accuracy, HellaSwag normalized accuracy and
ARC-Easy normalized accuracy. Report both raw and normalized accuracy.
For each compressed family versus dense, and CC versus each frozen direct
family, report paired item differences and family-wise intervals. A declared
noninferiority margin of **two absolute percentage points** applies to these
primary metrics. Require every pipeline difference and the conditional
average interval lower endpoint to be at least -0.02 for that task claim.
This is a stated practical tolerance, not proof of exact equality. The task
family contains all declared method/model/task contrasts. A failed task
check narrows any PPL-based conclusion; it is not silently removed.

## Actual cost and interpretation

Compute cost before reserved PPL. Use deployed shapes, unchanged masks,
remaining attention heads/KV, embedding/vocabulary operators, input service,
preload and final-query correction. Charge the frozen post-repair standard-cell instance area
at the fixed clock. Report all three per-pipeline ratios for every cost pair
and all twelve workloads. A favorable opportunity case requires a ratio
strictly below one on all three pipelines and the declared quality checks.
Report the available allowance for common unmodeled work; do not replace
area uncertainty with a bootstrap over deterministic circuit costs.

The result is an 8-by-4 physical-macro / 128-by-128 logical-schedule sensitivity.
It is not measured whole-chip latency, energy, or speedup, and does not sign
off SRAM, global wiring/control, memory access or other process corners.
Every circuit uses the same 796-by-796-micrometer outer boundary. The measured
cell-instance area excludes whitespace and is not an optimized silicon
footprint. Also report the modeled cycle ratio separately; see the
[precise area definition](PHYSICAL_AREA_DEFINITION.md). Small favorable margins must be stated numerically rather than marketed as
an accelerator victory.

The free-selection oracle is secondary and explicitly synthetic. It grants
CC direct-macro area, free row-dependent gather and no selector/group-map
metadata while preserving its packed tile count and heads. If it still loses
to a quality-eligible direct comparator on every pipeline, input/selector
optimization alone cannot rescue this fixed endpoint under the stated
arithmetic, tiling, preload and serial-scheduling contract. This does not
exclude different models, quality endpoints, quantization, tilings, overlap,
batching or architectures.

That inference also assumes the packed design's cell area is no smaller than
the selected measured direct reference. This measured area is not a proven
global circuit lower bound. Report the result as a zero-selector-premium
sensitivity at that reference area; see the area note above.

A complete negative boundary or a failed independent quality gate can support
an honestly scoped measurement result. Neither proves that all CC research is
a dead end. The main paper must distinguish completion of evidence from a
positive performance claim.
