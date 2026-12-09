# LC reference protocol, frozen before its new quality measurements

Date: 2026-12-01. This implements the four-stream mechanism in the team's
November 23 slides; it is not a reproduction of the unavailable GPT-2 code.

## Representation and fitting

For each selected input pair (a,b), share one positive FP16 c across every
output row. Each packed cell stores one FP16 coefficient and a two-bit choice
from [x_a, x_b, x_a+c*x_b, x_a-c*x_b]. Uncombined inputs remain singleton
columns. Scale and addition round separately to FP16; multiplication and
accumulation use the model's ordinary FP16/FP32 GEMM reference. This GPU
implementation measures quality, not systolic-array speed.

Use the existing dense-calibration RIA pair partition, Wanda partial-pair
selection and CC sensitivity-based integer tile allocation for both methods.
Do not optimize allocation separately for LC. Moments use 128 C4 sequences
of 2048 tokens. All fits minimize (w'-w)(H+lambda I)(w'-w)^T with
lambda=0.01*mean(diag(H)); solve in FP32, with TF32 disabled. No gradients,
fine-tuning or recovery training. LS is an established component, not a
standalone novelty claim.

For c in log2-spaced [1/4,4], select each row's direction by its isolated
linear-constraint cost (q^T w)^2/(q^T A^-1 q). Sum the minimum costs across
rows to select one shared c per pair. Main grid: 41 points, including 1.
Then jointly solve ALL pair constraints of a row, with singleton coefficients
free. Also solve the ordinary CC support and retain it for a row if its
post-coefficient-quantization anchored calibration objective is smaller.
This fallback uses no evaluation examples; it is not a held-out guarantee.

## Frozen experiment matrix

1. OPT-125M and OPT-350M: calibration seeds 0,1,2; block tile retention
   75% and 87.5%; LC versus the existing matched CC endpoints. Recompute a
   CC reference where required for forward/arithmetic equivalence.
2. c search: OPT-125M, seed 0, 75%; 11,21,41,81 log2 grid points versus
   41 points followed by four local bracket refinements, nine points per
   bracket. Refined search is a bounded reference, not a global optimum.
   Report proxy/objective, PPL and search/compression wall time. Cache/reuse
   shared preprocessing explicitly; never infer a 0.1% search fraction.
3. Curves: seed 0, both small models, 95%,90%,87.5%,85%,80%,75% block tiles.
   Endpoints already run above are reused, not duplicated.
4. OPT-1.3B: seeds 0,1,2 at 90%,87.5%,75% block tiles, both methods,
   if the bounded cloud allocation completes. Use the same families and
   dense-moment protocol; record any allocation change needed at that size.
   A partial run remains partial in the report.
5. Main quality: full WikiText-2 validation and the existing document-disjoint
   64-sequence C4 development holdout. The historical seeds and datasets are
   development evidence. Report paired document bootstrap intervals, all
   seeds and failures. +10% PPL versus dense is the predeclared gate on BOTH
   corpora. Do not promote a development result to independent confirmation.

## Hardware and scope

Charge one scale, two pre-add/subtract operations per pair/token, four-way
selection, c storage, selectors, maps, weights and input movement. Separate
128x128 tile work, simulated array compute cycles and complete modeled cost.
The older conventional-CC RTL experiment is not LC hardware validation.
Use the existing validated FP16 FMA components for a new LC edge/mux macro;
report synthesis/physical status honestly. Do not claim GPU runtime savings,
measured silicon speedup, or full-model acceleration from tile counts.

## Execution

At most two already-authorized GCP GPUs; finite four-hour STOP limits,
periodic result backup, explicit per-job status, immutable source hashes,
and shutdown after completion. Local GPU handles the first implementation
checks. Reuse existing models/moments/results only after provenance checks.
Preserve all original reports and papers; produce a dated LC supplement and
an updated standalone paper with source, figures, raw data and PDF.

## Execution amendment, before any compressed OPT-1.3B result

The official generic N:M pairing implementation spent about 95 seconds per
LSA round on an 8192-input matrix. Reuse the verified existing OPT-1.3B seed-0
FC2 pair/sensitivity cache (identical checkpoint and calibration token hash).
For newly needed 1.3B pairs, use the project's existing batched alpha=2 RIA
implementation: sum_r max(score[r,a],score[r,b]), two LSA rounds. This is the
same mathematical objective; changed FP32 reduction/ties can change pairs.
Record that provenance and share each final partition between CC and LC.
The first interrupted 1.3B preparation is retained; its dense moments resume
from disk. No compressed quality result informed this execution change.

## Fixed-slope hardware ablation, declared after the initial LC signal

Add c=1 (one candidate, no learned shared multiplier) at 75% for seeds 0,1,2.
This follow-up tests whether slope optimization is worth its additional
hardware. It is a declared development ablation; the 41-point main experiment
is retained regardless of the outcome. All remaining settings are identical.

## Exact-fit execution reuse

To avoid repeating an identical fit across budget points, later jobs may
reuse a completed layer endpoint only when model, method, calibration seed,
grid/refinement, dense-moment preparation, optimizer source hash, retained
mask, input partition/order, and layer dimensions match. Endpoint payload
hashes are verified. This is valid because fits use the original dense
weights and fixed dense moments; they do not depend on other compressed
layers. Each budget still runs the complete quality evaluation. Reused
layers record their source and zero incremental fit/search seconds, so
memoized wall times are not presented as cold compression time. The initial
immutable source archive remains preserved; the deployed runner amendment
and its per-result source hash identify the execution code.

In paired experiments, LC may also reuse the already completed, identical
CC layer fit for its calibration fallback check. Partition, support, data
and source checks are identical to those above. LC's slope search and joint
solve are unchanged; the CC objective is recomputed from the verified encoded
CC weights. CPU FP32 and CUDA FP16 tests require bit-identical endpoints and
objectives against the original complete LC routine. Reuse receipts identify
the CC endpoint, and timings remain incremental rather than cold pipeline
cost. This removes a duplicate solve, not an experimental setting.

## Secondary task evaluation, before observing any new LC task score

Evaluate full PIQA validation (1,838 items; raw accuracy primary) and
ARC-Easy test (2,376 items; length-normalized accuracy primary) at zero shots
with the pinned lm-eval 0.4.4 tasks and the existing task/document hashes.
Use OPT-125M and OPT-350M, dense and seed-0 75% CC, main LC, and fixed-c=1 LC.
All eight model/configuration endpoints are included regardless of outcome;
report paired accuracy differences and descriptive intervals. This is a
secondary development check, not a new selection objective or a claim of
accuracy equivalence from a non-significant difference. No additional
training or task-specific tuning is used. The idle local GPU executes these
after fixed-scale fits while the cloud card completes the 1.3B matrix.

## Hardware amortization extension

Report the complete 4x12 connected-array macro's synthesis, common-clock
physical estimates, and zero-delay mapped functional replay. Its four rows
do not represent the arithmetic amortization of a 128-row target array.
Therefore also measure complete single-column macros at 4, 16 and 128 rows,
for dense, ordinary CC, fixed-c LC and learned-c LC. All formats at a given
row count use the same flow, floorplan, library and clock target. Report
every row count; single-column area does not establish full-array routing,
SRAM/DRAM costs, silicon frequency or end-to-end model latency.

## Axis-selection control, before observing its quality results

Ordinary CC's Wanda axis choice and LC's inverse-metric direction choice
differ as well as their direction vocabularies. To isolate vocabulary size,
add CC-axis: use LC's same minimum isolated constraint cost, restricted to
the two coordinate axes, followed by the identical joint reconstruction.
Keep the original groups, selected pair subset, layer allocation and data.
Run 75% retention on all three 125M/350M seeds and seed 0 of OPT-1.3B.
Report this control regardless of outcome, alongside ordinary CC. It is a
declared stronger-control ablation, not a replacement of original results.
