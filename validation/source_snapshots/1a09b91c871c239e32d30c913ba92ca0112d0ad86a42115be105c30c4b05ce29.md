# Compiled-cost mixed pilot

OPT-125M, seed 0. Attention projections remain dense for all restrictions.
Per FFN, candidates are dense, graph widths 2816/2304/1536, and compensated
CC with those group counts and contiguous sharing k=1/4/8/16/32. RIA pairs
and the k=1 merged groups are fixed exactly as in A. Score each candidate by
its anchored-LS residual energy divided by the original FC2 output energy
on calibration covariance. This local reconstruction score is a selection
proxy, not a guaranteed full-model PPL ordering.

For each candidate, compute surviving FC1 rows from the actual selected support,
round the final FC1/FC2 shapes to 128-square tiles and account FP16 values,
input maps, group flags and dynamic selector bits. The fixed attention and
vocabulary matrix are included. The storage constraint is the dense linear
weight size; all individual candidates must satisfy their own dense FFN byte
bound, making the global constraint provably nonbinding for this first pilot.
Biases, nonlinear work, SRAM traffic and workspace are outside this screen.

Enumerate a direct architecture and selector architectures with minimum
independent granularity g=1/4/8/16/32, using the newly measured 32-receiver
macro area ratios at the common 10 ns target. Failed timing cases are excluded.
Architecture g can run logical k>=g by sending repeated selectors; therefore
charge the globally provisioned g area and g-granularity selector storage even
in layers that use larger logical k. Graph/dense layers still pay this global
area. No per-layer area rebate or unimplemented compressed-selector decoder.
Explicitly account both bank metadata and selector duplication. The cost model
assumes ready inputs and equal clock; output scatter is absent (no clustering).

Use the HSP-style exact work-budget DP, with candidate filtering for the pure
graph, pure CC, and mixed restrictions. Compare area-adjusted total linear work
at 90%, 92%, 94% of dense; integer work budgets are conservatively rounded down.
For each restriction/budget, choose the architecture and allocation only by
calibration reconstruction proxy, with deterministic ties. Evaluate all feasible
nine declared choices on WT/C4 development. Pure-method infeasibility is logged,
not replaced by an unrelated budget. Final confirmation is separately frozen.

This is a hardware-specific HSP adaptation, not a claim of a new knapsack
algorithm or globally optimal language-model loss. A positive result needs to
survive the model-level data and the known input-schedule limitations.
