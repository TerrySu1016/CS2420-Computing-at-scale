# OPT-350M: three-seed transfer of the previously selected batch-OBS recipe

Declared before either of the new 0.875-retention survivor studies has produced
a quality score. This document corrects the history stated in the frozen
[pure-diagonal transfer protocol](OPT350_CHEAP_SELECTION_TRANSFER_PROTOCOL.md):
`obs_parallel` was already tested on OPT-350M at retention 0.90, seed 0. It
improved old development C4 PPL from 20.827367 to 20.600509 and the then-fresh
64-document C4 set from 21.118798 to 20.882737. That run did not evaluate
WikiText. Those scores are development history, not new confirmation.

The pending pure-diagonal OBS + LS experiment is a new three-seed 0.875
ablation. It is not the complete transfer of the earlier OPT-125M finalist.
Preserve its protocol, code, launch and all results. This separate extension
tests the earlier fixed finalist, `obs_parallel`: inverse-diagonal OBS support
initialization, one simultaneous support-exchange proposal, exact LS refit,
and rowwise rollback if the anchored quadratic objective does not decrease.
The routine uses two LS fits and no sequential exchange loop. This is an
adaptation of established OBS/LS procedures, not a new algorithm claim.

Run retention **0.875**, old development seeds **0/1/2**, without changing
allocations, RIA pair partitions, singleton/pair split decisions, calibration
moments or the 1% damping rule. Use the unchanged `conditional_packing`
implementation with `method='obs_parallel'`. Require every original mask hash
and the original group partition before support refinement. The primary
method for this extension is the previously selected batch finalist; pure
diagonal OBS remains an ablation even if its development scores are better.
Do not choose a method separately for each seed.

Save source/asset hashes, all supports, deployment FP16 weights, group maps,
compression times, accepted-row/changed-choice counts and anchored objectives.
Verify finite weights, zero deleted weights, exact retained counts and
independent packed-matrix multiplication. The helper's accepted FP32 row
objective must not increase. This does not assert that the FP16-rounded
deployment tensor satisfies an exact FP32 KKT tolerance.

Evaluate the same WikiText validation tokens and old C4 development documents
for all three seeds. The development eligibility rule is unchanged: every
seed must be within +10% of its common dense reference on both datasets.
Report every paired change versus original RIA/Wanda + LS and pure diagonal
OBS + LS. A pass requires the complete stronger head/FFN structural frontier,
updated execution costs, and separately frozen independent confirmation
before any main-result claim. Do not open reserved seeds/documents here.

Serialize these three GPU runs after all three pending OPT-350M head/FFN
frontiers finish. No recovery training, resource rental, new grouping search
or new quality-dependent intervention is authorized by this extension.

Prior evidence: [cheap selection report](CHEAP_SELECTION_REPORT.md),
[old transfer ledger](results/cheap_transfer.jsonl),
[original finalist launch](cheap_finalist_launch.json).
