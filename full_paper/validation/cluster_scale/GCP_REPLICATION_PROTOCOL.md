# Fixed OPT-1.3B replication after the development frontier

Declared 2026-11-21 before the new outcomes. Existing 125M/1.3B development
results favor both established CC controls at matched static work. This new
experiment tests the adapted RIA grouping + one LS fit against two structural
controls. It does not claim a novel grouping algorithm.

## Frozen comparisons

- Checkpoint: the same pinned OPT-1.3B revision in the scale catalog, FP16
  forward, FP32 covariance/LS, FFN output projections only, zero gradients.
- Calibration seeds 23 and 37, each 128 x 2048 tokens drawn from the same
  previously pinned 512-document training pool. These are fresh draws, not
  disjoint training corpora. Both seeds must run regardless of the first result.
- CC: `nm_ria_lsa_ls`, three retained entries per group of four, one group
  assignment sweep, the existing singleton OBS choice and one anchored LS fit.
- Controls: `channel_obs_ls` retaining 7/8 (equal coupled FFN MACs/tiles), and
  retaining 15/16 (the already observed wider quality comparator). Both use
  the same dense calibration moments, global singleton OBS ranking and LS.
- No recovery, hyperparameter tuning, method replacement or seed selection.

## Evaluation and pass/fail

Primary: 64 long documents from the pinned official C4 validation shard,
starting after source row 1099, excluding recorded earlier text hashes. Take
the first 64 eligible unique documents with at least 2048 OPT tokens and use
their first 2048 tokens. Freeze the selected text/token identities before
GPU execution. This is a length-filtered validation sample, not whole C4.

Secondary: full nonoverlapping 2048-token WikiText-2 test windows. This public
test set has been used in earlier project phases, so it is not a newly unseen
confirmation set. It was not used to pick the present scale controls.

Pass only if **both seeds**, on **both datasets**, satisfy:

1. CC PPL is at most 5% above its own dense reference;
2. CC PPL is at least 1% lower than the equal-work 7/8 channel control;
3. report the 15/16 comparison regardless of sign; it is a secondary quality/
   work tradeoff, not another requirement chosen after seeing outcomes.

Report each seed separately and paired document/block-bootstrap intervals.
Two calibration seeds do not establish a precise population confidence interval
over calibrations. Any failed required condition fails the replication gate;
no rerun with another seed to rescue it. Dense reference and every endpoint
must be finite; incomplete execution is not a scientific pass or fail.

## Execution

Use a new auxiliary output directory on the already running A100 40 GB worker,
with at most 75 minutes, no additional VM and its unchanged hard STOP. This
shares the GPU with Qwen-3B, so timing is not benchmark data. Reuse the existing
environment; download only the missing pinned OPT-1.3B checkpoint. Preserve
source hashes, protocol and data manifest, raw per-window losses and endpoint
weights/masks. Backup failure is recorded separately and must not cause an
already completed model to be rerun. The parent can stop before this auxiliary
job ends; preserve and resume only incomplete work in a separately declared run.
