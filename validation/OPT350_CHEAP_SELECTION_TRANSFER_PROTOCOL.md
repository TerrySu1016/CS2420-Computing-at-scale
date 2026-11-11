# No-gradient compensation-aware selection transfer to OPT-350M

Declared before evaluating this extension. The low-cost inverse-Hessian
selection rule was tested on OPT-125M, but not on the existing OPT-350M
moderate-budget frontier. At retention 0.875, the original three-seed CC
recipe fails the common +10% quality gate because seed 2 exceeds the
WikiText limit. A better survivor choice might make this smaller layout
usable without adding inference operators or recovery training.

Fix retention **0.875**, original development seeds **0/1/2**, the existing
per-seed layer allocations, RIA pair partitions, calibration moments and
group split decisions. Reconstruct each original Wanda mask and require its
recorded hash before altering survivors. Within each combined pair, retain
the larger single-deletion OBS score `w^2 / diag((H + lambda I)^-1)`, where
lambda is 1% of the mean diagonal. Then use the existing exact anchored row
LS solver. No swaps, extra grouping search, basis transforms, gradients or
new sensitivity allocation are allowed in this extension.

Run all three seeds. Save weights, supports, groups, initializer/solver times,
source/model/calibration hashes and the same two development PPL evaluations.
Reuse the previously completed RIA/Wanda+LS scores as the fixed comparator;
do not rerun that completed quality category simply to obtain another result.
Verify the same initial mask hashes and frozen source/asset identities.

The primary development decision is whether **all three new pipelines** fall
within +10% of the same dense reference on both datasets. Do not select only
the best seed. Report every paired quality change versus the original recipe.
Passing is a candidate for stronger structural comparison and independently
frozen confirmation, not a publication or hardware-win claim. Failing closes
this exact transfer attempt; it does not exclude other compression methods.

OBS saliency, LS compensation and RIA grouping are established prior art.
This is a transfer and execution-feasibility test, not a new pruning algorithm.
The earlier three seeds and both evaluation sets are development history.
Reserved seeds 5/6/7 and final confirmation documents remain unopened.

Use the local GPU only after the currently queued matched-context study and
its conditional controls finish. The successful CPU-optimizer resource probe
is irrelevant to this no-gradient experiment; do not describe it as recovery.
