# Block-sequential collision coding: bounded development study

Frozen before this study's evaluations. The motivating all-linear OPT-125M
study passed its software-pilot gate; it did not establish novelty or area
benefit. This study changes calibration propagation, seed and development
sample size, so its results must not be spliced into the earlier size curve.

## Fixed comparisons

OPT-125M and OPT-1.3B, pinned revisions in the catalog. Each model receives:

1. Dense FP16 evaluation.
2. Symmetric per-output-row weight-only INT8 round-to-nearest; FP32 scales.
   This is a storage reference, not a matched-MAC or matched-area competitor.
3. SparseGPT 2:4 with its pinned kernel, blocksize 128 and relative damping .01.
4. Full four-direction pair coding, within-eight pairing search and one
   constrained LS fit, relative damping .01.
5. Budgeted coding: exactly two rich pairs and two axis-only pairs per eight
   inputs, joint pairing/mode search, same constrained fit.

All six Transformer-block linear maps are compressed. Embeddings, vocabulary
projection, normalization, biases, attention products remain uncompressed.
SparseGPT and coded methods use half as many nominal FP16 coefficient MACs.
INT8 retains all coefficient positions. Forward execution is a reference
implementation, including FP16-rounded input pre-adds; no acceleration claim.

For each method, process blocks in order. Collect all six input moments before
changing the current block, compress its six projections, then propagate the
compressed block outputs to the next block. This reproduces the block-sequential
flow of the pinned SparseGPT OPT script (not subprojection true-sequential mode).
SparseGPT receives the original kernel and settings, with an observational mask
hook. The dataset/token protocol is ours: no claim of reproducing its published
numbers. All methods receive identical raw calibration sequences but later
moments differ because their preceding compressed blocks differ.

128 C4 calibration documents x 2048 tokens, seed 11; first 32 windows of pinned
WikiText validation and 32 disjoint historical C4 development documents.
Existing `tokens_for_run` records document and token hashes. No test-set tuning,
new reserved confirmation data, gradient updates or recovery training.

## Decision and interpretation

For each corpus separately, full codes must reduce excess NLL over dense by
at least 30%, improve mean NLL by at least .05 nats over sequential SparseGPT,
and stay within +20% dense PPL to retain software-pilot eligibility. Report the
stricter +10% quality target separately. Also evaluate the budgeted candidate
using the same thresholds; do not redefine success if it fails.

Paired 10,000-draw window bootstrap, seed 421, is descriptive development
uncertainty, not calibration-seed variation or an independent significance
claim. Compare within-model dense-subtracted penalties across sizes; two
points do not establish a scaling law. INT8's quality and storage role must be
reported even if it outperforms coding. Full and budgeted dictionaries, LS,
matching and quantization are known components; this study tests whether a
hardware-constrained algorithm is worth further research, not novelty itself.

## Execution bounds

Two existing A100 workers at most, one model per worker, no duplicate endpoints.
125M: 90-minute machine cap. 1.3B: three-hour machine cap. Stop on completion,
failure or cap; back up logs and endpoints to the existing private research
bucket. No automatic retry, third worker or larger model launch. A source
archive with file hashes is finalized before billing starts. Preserve failed
attempts and require a separately recorded continuation to resume.
