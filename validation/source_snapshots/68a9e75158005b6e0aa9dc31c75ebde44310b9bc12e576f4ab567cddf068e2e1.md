# Head removal plus FFN packing: exact-cost calibration screen

Declared before calculating the new joint allocation. This is a development
screen, not a novel general dynamic-programming method or a quality result.

The new head/FFN structural baseline changes the previous comparison. Extend
its candidate family to include the existing independent-selection (k=1)
FFN packing candidates. Reuse only frozen single-block calibration KL scores
and head alternatives. Their sum omits within-block and cross-block interaction;
the assembled model needs separate evaluation before any quality claim.

Reconstruct the 36 FFN packing group/support maps from original FP16 weights
and calibration moments, and require their hashes to match the original
candidate cache. Do not recompute KL or read new evaluation text. All original
dense, coupled FFN removal and head removal choices remain available.

Primary workload: one decoded token with 128 existing context tokens, 128
FP16 input words per clock, 128-square logical tiles, K=1 row forwarding.
Use the corrected nonuniform execution model, map/selector preload, all
projections, dynamic attention, vocabulary projection and remaining heads.
The model's convention uses attention length 128; do not silently change it
to 129 in one arm. This is a fixed-context workload convention.

Construct an exact integer-cycle Pareto frontier, retaining separate states
for whether any packing is used. Charge the final measured K=1 area ratio
1.0386659516990273 to the entire CC-platform workload, including dense layers
and vocabulary work. The structural platform has area ratio 1. Do not charge
overhead only to the packed FFN. This is still the declared 8-by-4-to-128-square
macro sensitivity model, not a whole-chip measurement.

Compare both families at 95%, 90%, 85% and 80% of dense area-times-cycles.
The prespecified pilot branch is **85% only**: initialize and evaluate the
hybrid and its newly optimized structural comparator only if the hybrid uses
at least one CC layer and its additive calibration proxy is at least 5% lower.
Other budgets are diagnostics, not substitutes for a failed branch. No passing
proxy is a passing held-out result; the branch can fail after assembly.
Recovery, if pursued, needs a separate frozen equal-data/update protocol.

This tests a new combination within the project, not established novelty over
HSP or existing joint head/FFN pruning. Keep complete paths, source hashes,
all budget outcomes and failures. Confirmation data remain unopened.
