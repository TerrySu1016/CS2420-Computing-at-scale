# Collision direction coding: second bounded development screen

This is a NEW hypothesis relative to this repository, not an established
algorithmic novelty claim. Freeze this protocol and executable sources before
looking at the new method's real-layer errors. Retain the earlier routing test.

## Candidate and controls

Replace ordinary pair selection `a*x_i` or `a*x_j` with the fixed bank
`a*x_i`, `a*x_j`, `a*(x_i+x_j)`, `a*(x_i-x_j)`. For each output row and pair,
store one source-precision coefficient and two selection bits. This is a
shape/gain code with four directions, NOT 50% effective weight sparsity.
There is still one conceptual packed MAC per pair, with extra shared pre-adds.

Choose the input pairing offline within each contiguous eight-input macro.
For each of 28 candidate pairs and each direction, score the exact cost of its
single homogeneous weight constraint using the dense damped inverse Hessian.
Minimize the summed row-wise best-direction costs over all 105 perfect pairings.
Then impose all chosen linear constraints simultaneously with one anchored LS
solve. Use `.01 mean(diag(H))` damping and FP32 arithmetic; store FP16
coefficients and expand them exactly for analytical error evaluation.

Compare against:

1. Axis-only two-code version, using the same pairing search and one LS fit.
2. The prior screen's best ordinary 2:4 partition, with exhaustive 35 partitions,
   identical moments, eight-input macros and four packed MACs per macro.
3. The prior unrestricted 4:8 quality reference (extra routing cost), reported
   for context only, not as a guaranteed bound on this different feasible set.

Reuse the same six OPT-125M/350M layer probes, calibration data, and historical
eight-document development subset. No confirmation datasets or gradient updates.
Preserve complete endpoints, source/asset hashes and per-method elapsed times.

## Gate and interpretation

The four-code candidate must reduce held-out NMSE by at least 20% (geometric
mean separately on both models) compared with the STRONGER of the axis-only
and best ordinary 2:4 controls in each layer; no layer may worsen by over 5%.
Run all six layers. Historical routing results are known when designing this
extension; it is an adaptive DEVELOPMENT screen, never a new confirmation.

Separately evaluate the actual coded forward operation on the same development
activations, with FP16 rounding of input sums/differences, and require it to
meet the same gate. Analytical covariance NMSE alone is insufficient for
promotion. Final output accumulation is FP32 in this reference.

Local success licenses a later whole-model pilot, not a publication claim.
Global-permutation/official-pruning and quantization controls, other model
families, new data, and circuit measurements remain required.

## Costs that must not disappear

Per eight-input macro: four coefficients, eight selector bits, four 4-input
mux lanes, eight pre-add/subtract operations per token shared across rows.
The ordinary 2:4 control has four 3-input mux lanes and no pre-adds. Thus this
is matched packed-MAC count and coefficient storage, NOT matched area,
energy, latency, dense effective nonzeros, or input-endpoint count. Input
reordering, broadcasts, pre-add storage and FP16 addition hardware must be
charged. No speedup is claimed from a dense PyTorch reference implementation.

## Novelty constraints

Direction/magnitude decomposition is established shape/gain vector coding.
Input-sum lookup is established LUT arithmetic. LS and minimum-cost matching
are established. The fixed four-direction bank itself cannot support a novelty
claim. If useful, the research question becomes whether hardware-constrained
collision coding plus one-shot calibration yields a new, measured CC
quality/cost operating point. That contribution is currently UNVERIFIED.

Primary sources to compare before a paper claim:

- [LUT-GEMM](https://arxiv.org/abs/2206.09557).
- [Optimal Quantization using Scaled Codebook, CVPR 2021](https://faculty.ucmerced.edu/mcarreira-perpinan/papers/cvpr21.pdf).
- [HADVQ, 2026](https://arxiv.org/abs/2611.22721): directional coding is explicitly
  a related approach; abstract inspected, detailed method comparison pending.
- [VENOM, SC 2023](https://spcl.inf.ethz.ch/Publications/.pdf/castro-sc23.pdf),
  input candidates, metadata and sparse execution.
