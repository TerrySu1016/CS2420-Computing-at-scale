# Statistical specification for the unopened confirmation

Written before any main-confirmation endpoint or reserved-document model
prediction exists. This specifies the inference machinery, not the final
recipe, primary comparator, workload or contrast family. Those choices must
still be frozen in the main launch after the development controls finish.

## Experimental units and paired estimands

Construct separate models from calibration seeds 5/6/7. Report each pipeline's
quality and hardware outcome, including failures. Three pipelines are not
enough to make a precise population-of-seeds claim. The primary paired
intervals are explicitly conditional on those three fixed pipelines.

The reserved C4 set has 256 distinct documents, each contributing one 2048-token
window and exactly 2047 scored targets. Keep the first target of every window
unscored and reset context between documents. Compare corresponding document
mean NLLs. Average the paired NLL differences across the fixed pipelines, then
resample the 256 documents jointly for all pipelines and both methods. The
exponential of the mean difference is the ratio of geometric-mean PPLs across
the fixed pipelines. It is not the arithmetic mean of their PPL ratios.

For PIQA, HellaSwag and ARC-Easy, compare binary correctness on the same full,
pinned benchmark items. Resample corresponding items jointly across pipelines
and methods. Report percentage-point differences. Item bootstrap uncertainty
is conditional on the benchmark's item-sampling approximation; it does not
account for unknown shared-source clusters, training-data overlap or dataset
shift. Primary metrics remain PIQA raw accuracy, HellaSwag normalized accuracy,
and ARC-Easy normalized accuracy. Include the other recorded metric as a
secondary descriptive result.

Never flatten pipelines and documents into a larger pseudo-independent sample.
Never treat concatenated WikiText or official-C4-loader windows as independent
documents. Standard benchmark PPL is reported descriptively; document-paired
inference uses the separate reserved C4 document set.

## Fixed comparisons and multiplicity

The final launch must list every primary contrast, its direction, benchmark and
complete family membership before scores are read. All planned contrasts,
including failed, unavailable or unfavorable ones, count toward their family's
size. No post-result choice of a weaker comparator, preferred budget, context,
hardware workload or seed is allowed.

Use 50,000 paired bootstrap replicates with RNG seed 24221110. Report ordinary
95% percentile intervals and Bonferroni-adjusted percentile intervals for the
declared family. These are approximate bootstrap intervals, not exact
finite-sample coverage guarantees. The same document resample applies to every
pipeline within a contrast. Also display all seed-specific point differences
and descriptive document intervals. Those seed-specific intervals are not an
additional route to a positive primary claim.

The +10% quality requirement is not relaxed. Report both pointwise feasibility
for every pipeline and uncertainty around the corresponding dense-PPL ratio.
Distinguish a point estimate below the limit from evidence whose upper interval
also lies below it. Hardware costs are deterministic under the declared model;
document CIs do not cover process corners or omitted hardware components.

## Implementation and validation

[paired_inference.py](paired_inference.py) enforces equal unit identities and
order, explicit pipeline identities and family size, finite values and binary
task correctness. Synthetic tests cover a known PPL ratio, exact null pairing,
shared-document resampling, rejection of reordered units, multiplicity and
the failure mode where duplicated pipelines falsely tighten an interval.

This file does not authorize opening reserved data. The sealed main launch,
construction receipts and endpoint evaluation launch are separate requirements.
