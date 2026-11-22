# Fixed two-seed replication: OPT-1.3B

Frozen replication gate: **PASSED**.

Both seed 23 and seed 37 must retain PPL within +5% of dense and beat the
equal-work channel control by at least 1% on both datasets. No seed or
threshold was changed after outcomes. This checks an established CC construction;
it does not turn LS or RIA grouping into a novel algorithm.

| Seed | Dataset | Dense PPL | CC change | Equal-work channel change | Wider channel change | CC vs equal-work channel (descriptive 95% interval) |
|---|---|---:|---:|---:|---:|---:|
| 23 | c4_confirmation | 13.7427 | +0.410% | +5.863% | +2.827% | -5.151% [-5.923, -4.478] |
| 23 | wikitext_test | 14.6237 | -1.528% | +6.076% | +4.939% | -7.169% [-8.057, -6.432] |
| 37 | c4_confirmation | 13.7427 | +0.369% | +6.744% | +3.220% | -5.972% [-7.305, -4.797] |
| 37 | wikitext_test | 14.6237 | -2.031% | +10.048% | +5.949% | -10.976% [-12.689, -9.531] |

CC retains 75% of each FC2 projection. Equal-work channel removal retains
87.5% and receives credit for the coupled FC1 compaction; the secondary wider
control retains 93.75%. All methods use identical per-seed dense moments,
one anchored LS fit and zero gradient updates. Each performs dense GEMMs
for numerical evaluation; no hardware timing was measured.

The 64 primary C4 documents come from the official validation split, after
the previously used prefix, with stored document-hash exclusions. They are
length filtered and do not represent the complete C4 validation distribution.
WikiText test is secondary and has been used in earlier project phases.
Calibration draws share a training pool and can overlap. Intervals resample
paired evaluation documents/blocks, not the two calibration seeds.

This replication improves the evidence for the quality/work tradeoff. Strong
method-specific baselines, downstream tasks, full input-delivery cost and
novelty remain separate requirements for a publication claim.
