# Stronger moderate-budget structural control on OPT-125M

Freeze this grid before its new endpoint evaluations. It complements the
three-seed batch-OBS 0.82 experiment and includes the 4,008-tile recovery
control budget. This is a stronger baseline, not a new pruning contribution.

For seeds 0/1/2, use the same 128 pristine-dense calibration documents and
moments as the existing development studies. Score individual interventions
with whole-model teacher KL on their first four calibration sequences.
FFN widths are 3072 down to 1536 in steps of 128. Remove 0/2/4/6 attention
heads, ranked by the existing activation-weight score and compensated by the
same anchored LS solver. Use actual graph compaction and fixed head dimension.

Combine the independently measured FFN and head losses additively for the
same integer dynamic program. Evaluate every nominal decoder-tile retention
0.775/0.80/0.82/0.85/0.875. The first is exactly 4,008 tiles. No whole-model
evaluation score enters allocation. Retain a pure-FFN proxy comparator, and
do not infer that a better additive proxy guarantees better held-out quality.

Seed 0 already has all three head intervention scores and three non-dense
FFN width scores (2816/2304/1536). Reuse those exact scores after checking
source, calibration and candidate-file identities. Compute only missing
widths. Other seeds require new candidate scores. This explicit reuse is
not a new replication. Save every compacted endpoint and all actual shapes.

The old candidate manifest predates the direction-D launch-v4 to launch-v5
transition. Its archived construction source differs only in cache/launch
reuse and later hardware-flow acceptance, and the archived hardware-profile
utility differs in handling ineligible routed circuits. The FFN intervention
calculation and its imported LS/quality functions are unchanged. Pin these two
historical source archives and the current files explicitly at launch; do not
silently replace their historical hashes or recompute their recorded scores.

Run the unchanged WikiText-2 and 64-document C4 development evaluations.
All three seeds must pass both +10% limits for a family/budget to enter a
quality-matched frontier. No seedwise best-budget selection. Independent
calibration seeds 5/6/7 and reserved C4 confirmation remain unopened.

These endpoints have no gradient recovery. Any comparison with the newly
passing long-context recovered CC must also give the selected strong control
the same recovery data, objectives and updates before claiming superiority.
