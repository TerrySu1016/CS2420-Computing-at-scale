# Frozen OPT-1.3B quality / array-cycle join

This continuation uses the completed replication seeds 23 and 37. No new
compression, training, calibration selection, PPL evaluation or GPU job is run.
The purpose is to join the measured PPL endpoints to an explicit implementation
of their actual format, rather than transferring the unrelated DeiT timing.

## Fixed implementation and workloads

- The saved RIA/LS endpoint retains three weights in every four-column group
  of all 24 FC2 projections. Its three physical slots use overlapping candidate
  pairs `(x0,x1)`, `(x1,x2)`, `(x2,x3)`. Row-dependent choices exactly reproduce
  the existing support. This is an encoding, not a new pruning algorithm.
- Use the existing independent two-choice PE, not an unimplemented shared-input
  frontend. Charge six input deliveries per four-column group. Complete groups
  remain within each 128-column tile: 42 groups / 126 useful columns at most.
- Array: 128 x 128, one FP16 multiplication / FP32 accumulation per PE per
  logical cycle; one register-link hop per cycle. This throughput is an
  architecture assumption, not a demonstrated 128 x 128 clock frequency.
- Sweep 64 / 128 / 256 FP16 on-chip input words per cycle, and 1 / 128 / 2048
  input tokens per projection. Both methods have the same external interfaces.
  Separate partial-read and partial-write interfaces each supply 128 FP32 words
  per cycle. Assume conflict-free indexed SRAM service; no bank hardware is built.
- Choose the smallest feasible periodic token issue interval from an explicit
  input / partial-sum calendar. This is one scheduler, not an optimal lower bound.
- Cold serial phases per tile: transport padded FP16 weights and metadata over
  a 128-FP16-word configuration interface, install for 128 cycles, then compute.
  No overlap, double buffering, warm persistent weights or off-chip traffic.
- CC metadata includes one selector bit per PE, two arity bits per column and
  four logical input addresses per group. No free permutation or input reuse is
  credited. Full padded rows and columns incur installation and traversal cost.
- Include all 24 layers' Q/K/V/output linear projections, FC1, FC2 and the
  vocabulary projection at every token. Match their useful MAC count to the
  original model inventory. Exclude attention QK/AV, softmax, normalization,
  activation, residual, KV cache, embeddings, host and DRAM. These are **linear
  operator cycles**, not end-to-end prefill/decode latency.
- Channel controls retain 87.5% / 93.75% FFN channels. Credit compaction of both
  FC1 output rows and FC2 input columns. Quality is their actual frozen PPL.

## Evidence checks

Verify the raw result hashes against the prior summary, then download and hash
all 48 saved CC FC2 tensors. Check tensor hashes, three-of-four supports and
bit-exact FP16 weight reconstruction for every layer. The schedule is independent
of selector values because both candidates are always supplied.

For each layer, replay the first eight rows and first four learned groups through
three chained 8 x 4 register-link tiles with four fixed synthetic FP16 input
vectors. Compare against an independent FP64 dense dot product. These probes are
not held-out model data. Generate exact FP16/FP32 FMA oracle vectors and run the
existing Verilog tile with Icarus. Also compare the full FC2 mathematical packed
operator on two fixed synthetic vectors for layer zero of both seeds.

Packing identity does not establish full-model RTL numerical equivalence: fused
MAC order differs from GPU dense GEMM. Existing measured PPL must be labelled as
GPU endpoint PPL, not PPL measured by the simulator. A full finite-precision model
pass would be required for that stronger claim.

## Interpretation fixed before execution

Report every bandwidth/workload point, including slowdowns. Use the prior +5%
PPL gate; do not change it after seeing timing. A positive outcome is conditional
measured-quality plus simulated-linear-cycle evidence at equal PE count and
assumed clock. It does not guarantee equal-area, physical frequency, energy or
whole-system speed. Report clock-period headroom and do not combine this run
with the unrelated measured deletion-index frontend area.
