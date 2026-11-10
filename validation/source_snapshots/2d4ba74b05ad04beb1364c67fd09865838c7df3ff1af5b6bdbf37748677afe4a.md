# Adaptive development extension, before new-document evaluation

The first screen revealed that the established inverse-diagonal OBS score beats
the costlier survivor-exchange search on the two existing development datasets.
Before opening the reserved new documents, test two additional combinations:

1. **Conditional group placement:** use `w^2 / diag((H+lambda I)^-1)` both to
   choose survivors and to choose which fixed RIA pairs should be combined.
   Other RIA pairs remain two singletons. Keep identical per-layer counts.
2. **OBS-initialized batch exchange:** keep the original combined-pair set,
   start from the OBS mask, then perform the same one simultaneous proposal
   and exact refit/rollback as before. No extra rounds or tuned thresholds.

Both use OPT-125M, seed 0, 75% decoder tile budget, the existing two development
datasets and the same exact LS regularization. Neither uses new evaluation
documents. All outcomes are retained. Select the finalist across all seven
methods using the original both-dataset improvement, <=3x baseline compression
time and minimum mean log-PPL rule. Then freeze it before new-document evaluation.

The first variant changes pair/singleton status, so it is a matched-resource
comparison, not an isolated within-fixed-groups survivor comparison. Weight
slots, selector counts, group count and declared map/flag storage remain equal.
The RIA partition and layer allocation do not change. This is an application of
established OBS saliency to the CC group decision; novelty is not established.

Also freeze an exploratory OPT-350M seed-0 90%-budget baseline/finalist pair
before inspecting its outcomes. This is a transfer check, not a second-model
confirmation with multiple calibration seeds or an architecture comparison.
