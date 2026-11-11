# Selection occupancy and input service

Declared 2026-11-10 before running this diagnostic. This is a mechanism audit
of the completed direction-A experiments, not new quality evidence or an
independent confirmation. No endpoint or compression configuration is selected
using this analysis.

For each saved OPT-125M and OPT-350M direction-A configuration, reconstruct
its support from the recorded group map and row ordering, original weights,
and calibration diagonal. Require exact agreement with the recorded mask hash.
Use the recorded ordering for clustered cases; do not rerun floating-point row
clustering and silently substitute a different ordering. Do not run LS or GPU
quality evaluation. Measure selected input identities, not near-zero weights.

Count how many distinct candidates each pair requires in every 128-row output
tile. Report one-input versus two-input pairs, the fraction of pair input
loads that can be omitted, all support-selected FC2 input words, global producer
elimination, and each configuration's already published development quality.
For clustered cases, report both the original row order and the favorable
clustered execution order. The latter requires output placement or scatter;
its implementation is not free and this diagnostic does not price it.

The reference equation is an elementary occupancy identity, not a novel
theorem or a claim that Transformer selectors are independent. With n
independent selector decisions and probabilities p_j over alpha candidates,
E[distinct inputs] = sum_j [1 - (1-p_j)^n]. Uniform selection gives
alpha * [1 - (1-1/alpha)^n]. If k rows share a decision and k divides R,
n = R/k. For R=128, alpha=2, k=16, the independent uniform reference still
requires 1.9921875 of two inputs. Selector-bit savings and input-service
savings are different quantities. Measured supports, not this reference
assumption, determine any actual input-service claim.

The port lower bound is the number of necessary input words divided by port
width, under the declared no-cross-tile-multicast contract. It does not price
SRAM banking, reuse between simultaneous arrays, overlap of preload and
compute, or activation-dependent skipping. General CC impossibility does not
follow from this diagnostic.
