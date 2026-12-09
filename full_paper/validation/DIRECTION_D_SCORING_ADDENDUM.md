# Whole-model scoring before the D pilot

This addendum supersedes the local-NMSE selection proxy in the unexecuted D v1/v2
launches. No D candidates or development PPL results existed when this decision
was made. The candidate grid, LS, compilation cost, hardware eligibility,
budgets and exact resource allocator remain unchanged.

Score each actual layer candidate by KL(dense model || model with that one
candidate layer), using the first four fixed 2,048-token calibration sequences.
Graph candidates physically narrow FC1/FC2. CC candidates install the exact LS
weight and mask; support cleanup is algebraically equivalent and its negligible
floating-point effects are outside this scoring step. Restore the original
layer before constructing the next candidate. Clamp negative numerical KL to
zero and retain the raw value. Sum candidate scores in the allocator.

This follows the whole-model sensitivity principle already used by the stronger
earlier baselines. Pure graph, pure CC and mixed restrictions receive exactly
the same measured candidate table. Keep local covariance reconstruction energy
as a diagnostic, rather than assume equal error in different layers has equal
language-model importance.

The sum of isolated-layer KL values is still a proxy. Interactions between
compressed layers can reverse its ordering. All nine declared development
choices will therefore be evaluated; any finalist must pass the separate,
previously reserved document confirmation.
