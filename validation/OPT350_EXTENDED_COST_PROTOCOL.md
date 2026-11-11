# Execution comparison for the extended OPT-350M quality frontier

Declared while the new model evaluations are pending. First complete and
audit all three seeds for both survivor studies and all four head/FFN budget
points. Include all results in the report. A family/budget enters the
quality-matched frontier only if every seed passes both +10% dense-PPL limits.
Do not choose a different method or nominal budget for each seed.

Keep the existing original CC 0.90, refined FFN structural 0.935 and dense
fallback in the comparison. Add batch-OBS 0.875, diagonal-OBS 0.875 as an
ablation, and the stronger head/FFN budgets 0.90/0.925/0.935/0.95. Retention
labels refer to each method's original construction rule; they are not
assumed to be equal executed work. For the primary transfer interpretation,
batch-OBS remains the previously fixed method, even if its ablation is better.

Reconstruct every new packed layout from its saved groups and every structural
layout from its physically compacted matrix shapes. Verify saved tensor/support
hashes, group partitions and per-group cardinality. Count embedding projections,
the 50,272-by-512 vocabulary operator, remaining attention heads and KV storage.
Reuse the validated nonuniform issue schedule, serial metadata/weight preload
and the same final-query prefill optimization for all candidates.

Evaluate prefill and decode at lengths 128/2048, input bandwidths 64/128/256
FP16 words per clock, and row-broadcast clusters 1/4/8 on 128-by-128 logical
tiles. Decode length includes the current key/value. Report each seed's cost.
For a descriptive frontier, each platform chooses one eligible family/budget
by its worst-seed cost, rather than picking the best recipe per seed. Preserve
all choices and alternatives. In a later join to measured physical area, each
platform must also choose its own implementation from the same architecture
family. The direct baseline may always use dense.

The circuit measurements cover 8-by-4 macros. Combining them with 128-by-128
logical schedules is a scaling sensitivity, not routed full-array performance.
Area times cycles is the stated resource metric; it is not measured energy or
equal-area throughput. SRAM/banking, global wiring, controller, nonlinear
operators and output buffering remain outside the measured boundary.

No new quality evaluations or confirmation-data reads occur in this analysis.
