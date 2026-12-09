# Cheap CC support and input-basis screen

This is a development screen, not a preregistered publication or novelty claim.
The preceding four-matrix pilot is retained, including unsuccessful candidates.
No PPL was used to choose the batched proposal rule. Cap 256 and all negative
proposals produce identical masks in the pilot; use all negative proposals to
remove this hyperparameter. There is one simultaneous proposal, two exact LS
fits, and per-row rollback if the anchored optimum does not improve.

## Fixed full-model screen

OPT-125M, calibration seed 0, 75% decoder linear tile budget; use the exact RIA
partition, pair/singleton status and layer allocation from the prior LS screen.
All methods use anchored LS with eta=0.01, no gradients or producer compaction.
Methods: score + LS; inverse-diagonal OBS score + LS; parallel exchange + LS;
group-constrained SparseGPT mask + exact LS; adaptive identity/Hadamard pair
basis + exact LS. All five outcomes are reported. Full WikiText-2 validation
and the existing 64-document C4 development set are already-used development
data. The previous LS-selection confirmation set is no longer untouched.

The SparseGPT adaptation uses the frozen learned input permutation and mixed
singleton/pair groups. Its ordinary contiguous 1:2 special case must match the
pinned official implementation. This is a declared variant with final exact LS,
not a reproduction claim for the paper's original full-model protocol.

Choose a finalist only if it improves both development PPLs relative to the
score baseline. Prefer lower mean log-PPL across the two datasets among methods
whose compression stage takes at most 3 times the matched baseline. If the
pair-basis method wins, its added arithmetic and unmeasured area must be reported;
no free-rotation or measured-acceleration claim is allowed.

## Follow-up and failure conditions

Freeze the chosen method before evaluating new documents. Build its seed 1
75% and seed 0/1 87.5% endpoints with unchanged settings. Compare against the
existing, hashed score and expensive-search endpoints on a newly reserved set
of 64 C4 documents. Exclude every known calibration, recovery and evaluation
document ID/full-text hash, including the last LS-selection confirmation set.

Primary: paired document NLL differences averaged over the two fixed calibration
pipelines. Two budgets use two-sided 97.5% bootstrap intervals (20,000 draws),
with both seed ratios below 1 required for a positive budget. Practical target:
at most 3x baseline compression time and at least 80% of expensive-search NLL
improvement on fresh documents, at both budgets. Failure is reported if either
budget misses the target. No post-confirmation tuning on these documents.

Additional original-basis methods keep the same deployable group count,
weight slots, selector bits and tile work. The pair-basis alternative needs a
per-pair basis flag and two adds per transformed pair/token. Normalization is
folded into weights. Its reference forward explicitly performs FP16-rounded
activation add/sub; a folded dense weight must not stand in for this operation.

Timing starts from cached calibration moments/RIA pairs. It is compression
stage time, not total pipeline preparation, inference speed or repeated-run
latency measurement. PPL is not downstream-task accuracy. No claim of a new
algorithm, Transformer-vs-CNN advantage or publishable paper follows by itself.
