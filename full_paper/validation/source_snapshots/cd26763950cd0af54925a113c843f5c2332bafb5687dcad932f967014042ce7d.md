# Development replay before independent construction

This audit opens only the already used seed-0 calibration stream and saved
development endpoints. It waits for the entire serialized development GPU
queue. It does not launch independent calibration or any quality evaluation.

For both OPT-125M and OPT-350M:

1. Recollect all 128-by-2048 pristine-model moments with the new layerwise
   orchestration and compare every matrix and count with the existing cache.
   Require exact tensor equality. Rebuild the first block's four RIA partitions
   and require exact identity with the old partitions.
2. Run the new candidate-score orchestration for the first real block, while
   keeping the entire real model for the forward KL intervention. Stop through
   the next block's moment-reader callback, after all first-block restorations.
   Compare its four CC scores, all fine FFN scores and all head scores with the
   old tables. Tolerance is absolute 1e-8 plus relative 1e-6; record actual
   differences. This checks representative scoring, not all possible scores.
3. Reconstruct a complete batch-OBS initializer and a complete coupled
   head/FFN initializer using the recorded score tables. Compare every saved
   FP16 weight, bias, normalization state, support and grouping exactly with
   the independently executed development constructors. Budgets are 0.82 and
   0.775 for 125M, and 0.875 and 0.90 for 350M, respectively.

Record all input and source hashes. Failures remain on disk. No final recipe
may be frozen on the strength of this audit until both models pass. This is
construction and numerical-regression evidence, not new benchmark evidence.
