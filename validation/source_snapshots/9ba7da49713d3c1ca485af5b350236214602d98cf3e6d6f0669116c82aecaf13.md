# Logical workload accounting for row-cluster broadcast

Declared before computing this schedule extension. Reuse the hash-audited
OPT-350M +10% development layouts from the nonuniform issue study. Evaluate
K=1/4/8 on the same 128-by-128 logical array. This is a logical scheduling
extension, not a claim that the measured 8-by-4 macro scales physically.

Input issue, arities, weight/selector/map preload, numerical support and total
MACs remain unchanged. Replace row-wavefront latency R by ceil(R/K). Preserve
R in weight and selection preload. Use the same option set for dense,
structural pruning and CC. Verify K=1 against every prior linear and generation
workload, including last-token-only project_out and lm_head and explicit QK/AV.

Measure 1/128/2048 token linear workloads, input capacities 64/128/256, and
prefill/decode at 128/2048 context. Use maximum cost over the three existing
development seeds with dense fallback. No new quality evaluations occur.
The fixed +10% quality frontier is not an exact equal-PPL interpolation.

Independent cycle execution tests must cover mixed one-/two-input columns,
nonzero incoming partial sums, irregular starts and incomplete row clusters.
Require exact FP64 ordered-arithmetic agreement and unchanged input calendars.
The RTL study separately checks bit-exact FP16/FP32 fused arithmetic.

Keep the existing parallel output boundary: up to R FP32 words may emerge in
one cycle. Clustering changes bursts, so finite output-port/buffer costs must
not be silently omitted from a whole-accelerator claim. Calendar/address
controller, SRAM banking, global interconnect and output storage remain open
costs. Candidate forwarding and a measured small-macro area ratio are separate
evidence, not a complete implementation of a 128-by-128 machine.
