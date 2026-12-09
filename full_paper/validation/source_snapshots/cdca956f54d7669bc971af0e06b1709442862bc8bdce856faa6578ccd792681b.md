# Second model: declared before outcomes

OPT-350M revision is pinned in the phase-4 asset manifest. Development seed 0 uses the same 128 x 2,048 C4 calibration tokens as OPT-125M, after verifying tokenizer vocabulary and merges are identical. Evaluate the existing WT validation and document-disjoint C4 development sample. These are not new confirmation data.

Run dense, then fixed-allocation CC + LS, own-sensitivity CC + LS, and own-sensitivity graph-consistent FFN pruning + LS at 87.5% and 75% of block-linear tiles. Do not tune these budgets after outcomes. Dense has 18,432 block tiles, 1,572 language-head tiles and 64 embedding projection tiles. Count the latter two unchanged operators. Exact matched caps are 16,128 and 13,824 block tiles.

Calibration collects one block's six input moments on GPU and transfers hidden states to host between blocks. RIA pair partitions remain the existing pinned component. Each half-width sensitivity intervention uses the same four calibration sequences and teacher KL as the first model. The shared quadratic discrete allocator is reused for both methods.

The inverse-Hessian constrained LS identity solves the same fixed-support anchored objective as the original implementation. Require a real-GPU, real-covariance primal/dual comparison before use. Record each operator's numerical residual; abort on failure. Standard algebra is not a novelty claim.

This initial scale check has one calibration seed and two budgets; it cannot establish seed robustness or a full cost frontier. Fresh seeds 3/4 and new disjoint confirmation documents remain reserved until development decisions are frozen. Do not claim that OPT-350M is identical to OPT-125M except in size: it also uses post-layer normalization and a 512-dimensional embedding projection.
