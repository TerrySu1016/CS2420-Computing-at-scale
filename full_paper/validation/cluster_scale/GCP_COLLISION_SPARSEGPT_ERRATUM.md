# SparseGPT normalization correction

The original collision campaign supplied `2 * mean_token_covariance` to
SparseGPT. Its author `add_batch` routine instead yields twice the sum of
token outer products divided by the number of input sequences. With equal
2048-token windows, these differ by 2048. Pure relative damping would be
scale invariant, but the kernel first replaces every dead-input diagonal
with the absolute value 1, then calculates mean-diagonal damping. Thus the
original moment substitution is not generally equivalent to author behavior.

Preserve the original raw campaign and mark its SparseGPT numbers as the
normalized-moment variant. Correct only that baseline by using the pinned
kernel's actual `add_batch` hooks, original block-sequential propagation and
the same samples, tokens, settings and model revisions. Reuse dense and all
candidate evaluations, without changing their methods or data. Keep the
original baseline as a normalization ablation; use the author-style baseline
for the corrected headline comparison and pre-existing quality/effect gates.

Run the two corrected baselines on the already-running 80 GB worker, sharing
the GPU with the original campaign. Runtimes are not performance benchmarks.
An auxiliary timeout of 25 minutes does not extend the worker's three-hour
hard stop. Back up to its existing campaign output under a separate correction
directory. If the parent powers off before completion, report incompleteness
and require an explicit recorded continuation, not an automatic restart.

Earlier local stress records using the same normalized-H adapter are also
protocol-specific controls, not official SparseGPT reproductions. No old raw
value is silently rewritten. The issue does not affect coded fitting or the
separate optimized partition-plus-LS control.
