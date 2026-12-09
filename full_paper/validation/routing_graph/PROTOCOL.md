# Bounded calibrated-routing development screen

Frozen before new layer-quality measurements. This is a candidate assessment,
not a novelty, full-model accuracy, or hardware speedup claim.

## Question and prior-art limit

Can choosing a bounded input-routing graph from calibration statistics reduce
held-out reconstruction error substantially beyond an exhaustively optimized
ordinary 2:4 partition? Generic overlapping-window sparsity is already described
in US20230334284A1 (2023), and sparse systolic multiplexing in US20250307348A1
(2025). VENOM (SC 2023) also combines shared input candidates and row selections.
Matching, inverse-Hessian pruning, permutation search and LS are established.
Any later method claim must concern a demonstrated graph-optimization algorithm,
with direct comparisons to this prior art; the ring wiring itself is not new.

## Immutable local screen

- Dense OPT-125M FC2 layers 0/5/11 and OPT-350M FC2 layers 0/11/23.
- Existing calibration seed 0, 128 sequences of length 2048; reuse cached moments.
- Eight historical development C4 documents from seed 38. They have previously
  been used in development. They are NOT fresh confirmation or official C4 val.
- Contiguous eight-input macros, four retained weights per output row per macro.
- Evaluate all 70 four-deletion costs using the damped dense inverse Hessian:
  `w_D^T (A_inverse[D,D])^-1 w_D`, `A = H + .01 mean(diag(H)) I`.
  This is exact only when all outside inputs remain available, hence a proxy
  for jointly pruning all macros. Both methods use the identical proxy.
- Control: all 35 unique partitions into two groups of four; select the best
  partition for each macro summed across all output rows, then the best legal
  row support. Each partition permits 36 supports and has four 3-input lanes.
- Candidate: 35 distinct permutations of a cyclic four-lane graph, generated
  before data by RNG seed 421, including the identity. Each permits 46 supports.
  Graphs are selected per macro, shared across all output rows, on calibration.
- Same graph count, but different support counts: report actual search time.
  The control exhausts its partition space; the ring search is not exhaustive.
- Reference: unrestricted 4:8 supports. This has extra routing requirements
  and is only a flexibility reference, never an equal-cost comparator.
- Each mask receives exactly one anchored global row-wise LS solve, eta .01,
  FP32 solve / FP16 endpoint, batch rows 4. No iterative fits or gradient updates.
- Every learned support must compile to four distinct logical inputs. Audit
  packed matvec against the corresponding dense masked matrix.
- Preserve all masks, weights, source/asset hashes, runtimes and raw NMSEs.

## Promotion gate

Candidate/control held-out NMSE geometric mean must be at most 0.80 separately
on BOTH models (at least 20% error reduction), with no individual layer ratio
above 1.05. All six probes must complete and routing audits must pass. Do not
change the gate after results. Report a failure even if some layers improve.

If this passes, prepare a separate full-model development protocol, stronger
global permutation and SparseGPT/ALPS controls, measured routing costs, and new
confirmation data. No A100 is started by this local screen. Passing does not
establish publication novelty, a PPL gain, or an equal-area speedup.

## Hardware scope

Both templates have four three-input lanes, 12 input-lane endpoints, fanout at
most two, four weight slots, and nominal eight direct selector bits per row per
macro. This DOES NOT establish equal physical cost: wire lengths, input
reordering, decoding, and programmable mapping costs can differ. Preserve the
chosen input maps; do not assume free arbitrary routing. A best 4+4 partition
may itself require permutations; charge both fairly in a later implementation.

## Verified references

- [Overlapping-window sparsification disclosure, 2023](https://trea.com/information/sparsifying-vectors-for-neural-network-models-based-on-overlapping-windows/patentapplication/bf93a0a0-a6aa-42d3-a0ef-d6cc9ce1a246): cyclic
  windows, selection without reusing the selected element, and mux realization.
- [Structured sparse systolic acceleration, 2025](https://patents.justia.com/patent/20250307348): sparse
  input selection in an accelerator. These are technical prior-art references,
  not a determination of patent applicability.
- [VENOM, SC 2023](https://spcl.inf.ethz.ch/Publications/.pdf/castro-sc23.pdf),
  section 3: shared column selection followed by per-row 2:4 selection.
- [DeMM, 2024](https://arxiv.org/html/2401.08179v1): relaxed sparsity through
  decoupled multi-port input storage. Wider support is not automatically free.
