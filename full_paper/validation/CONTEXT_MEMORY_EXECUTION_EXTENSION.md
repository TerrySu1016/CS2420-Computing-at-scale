# Context-control execution extension

The first native head/FFN long-context attempt had a transient severe slowdown.
Early stack samples showed update 2 after many minutes; the final sample before
termination had already advanced to zero-based update 159. The agent did not
revise the stop decision after that last sample, so interruption was unnecessary.
The [review](results/context_memory_interruption_review.json), original log,
stack samples, cancellation row, source and launch are retained. No 256/1024
quality endpoint or continuation state existed. Persistent paging and an
out-of-memory failure were not established.

## Resource change and numerical requirements

The existing KL loop chunks vocabulary probabilities but autograd retains the
chunks for backward. The new function wraps the **same** index selection,
FP32 log-softmax and `kl_div(..., log_target=True)` operations in non-reentrant
activation checkpointing. It retains shared FP16 logits and indices, then
recomputes intermediate probabilities during backward. It does not replace
the loss with a new formula, alter targets, positions, optimizer, dropout,
learning rate, masks, training data, context or update budget.

CPU tests require bitwise-equal losses and gradients, unchanged RNG state and
zero gradients at the excluded positions for both context lengths and two
precisions. The first arbitrary strict-half-storage assertion failed:
2,121,696 versus 4,218,816 retained bytes, a 49.71% reduction. The corrected
test uses the exact expected two shared FP16 arrays plus index storage; it
does not change a model-quality threshold. Original failed test output remains.
Full-vocabulary GPU random-tensor tests must pass bitwise loss/gradient checks
before any model restart. They measure allocation rather than model quality.

## Restart and fair comparison

The new head/FFN and SliceGPT runs start from their original exact initializers
with fresh optimizer state and the same seed. Keep the completed graph-fine
and graph-KL controls as explicit historical reuse: their loss expressions,
data and gradient calculations match the validated replacement. Record distinct
launch/source hashes for the new execution. The generator verifies that only
the KL-function import and isolated launch/result/cache paths change in the
full training runner. The frozen training loop is otherwise byte-for-byte
identical.

Before each full remaining control, run eight updates as a resource-only
preflight. Do not evaluate recovered quality or select a checkpoint from that
probe. Restart fresh for 1024 updates after successful finite gradients and
zero skipped updates. If the probe is still prohibitively slow, investigate
resources before starting the full run; do not reduce its training budget.

The new audit joins the two completed original controls and the two extended
controls, verifies both launch chains and the equivalence test, and retains
the interrupted attempt. Only after all four complete and audit does the
serial GPU queue proceed to the existing 350M development families. The six-arm
short-context audit and its results remain unchanged.
