# Ten further development experiments: compensation and FFN redistribution

## Decision

None of the ten declared recipes reached the promotion rule: improve both
development datasets and reduce their geometric-mean PPL by at least 2% versus
the current CC parent. Stop this bounded fixed-support affine-compensation
search and the two uniform FFN-only allocations. Keep the existing
`obs_parallel` parent as the default from this campaign.

This is evidence to stop these recipes, not a proof that all column combining,
all recovery training, or every allocation is a dead end. The screen uses one
OPT-125M calibration pipeline and the existing development datasets. No new
confirmation set was opened, no second-seed/350M superiority claim is made,
and the original quality gate was not relaxed after seeing results.

## What was tested

The historical starting endpoint is `obs_parallel`, seed 0, 75% decoder tile
work. Its weights, data and prior full evaluations were verified by hashes:
WT validation PPL **34.31876**, C4 development PPL **26.16196**. It took
**71.86 seconds** to construct from cached moments and RIA groups.

The first four experiments held packing groups, all masks, attention weights
and layer budgets fixed. They changed only FC2 weights and existing FC2 biases.
The first 32 sequences of the original 128-sequence calibration sample were
used; the parent support had been selected on all 128 sequences. Every candidate
was evaluated on all 122 WT validation windows and 64 C4 development documents,
with 2,048 input tokens per window. C4 is a document-disjoint development sample
within the pinned training shard, not the official C4 validation benchmark.

After those four failed, the one permitted adaptive extension tested sample
coverage and stability. It used all 128 original sequences and a fixed 2-by-2
grid: original-dense versus current-compressed ridge anchor, and multiplier
0.01 versus 0.1. There was no further damping search or selected layer update.

| Recipe | Calibration sequences | WT PPL | C4 PPL | Geometric PPL improvement | Additional recovery seconds |
|---|---:|---:|---:|---:|---:|
| Mean bias correction | 32 | 34.33592 | 26.16723 | -0.0351% | 10.98 |
| Affine LS, dense trajectories | 32 | 34.61551 | 26.27420 | -0.6466% | 31.50 |
| Local LS, compressed trajectories | 32 | 34.58151 | 26.27124 | -0.5915% | 32.91 |
| Teacher-block target | 32 | 34.77426 | 26.42262 | -1.1616% | 33.94 |
| Teacher / dense anchor / 0.01 | 128 | 33.96846 | 26.12579 | +0.5805% | 66.69 |
| Teacher / dense anchor / 0.1 | 128 | 33.86379 | 26.12020 | **+0.7444%** | 69.29 |
| Teacher / parent anchor / 0.01 | 128 | 34.00040 | 26.12558 | +0.5342% | 70.49 |
| Teacher / parent anchor / 0.1 | 128 | 33.96332 | 26.10267 | +0.6320% | 71.59 |

Positive percentages mean improvement; negative percentages mean degradation.
The best geometric result is not the best C4-only result. It requires about
141.15 seconds for parent construction plus recovery, excluding the common
original calibration/group preparation. Its WT PPL remains approximately
17.57% above the dense reference 28.8028297551, and its C4 PPL approximately
12.25% above 23.2695885065. It fails the +10% dense gate on both datasets.
Historical dense references are in the [Phase 3 ledger](./results/phase3.jsonl).

## A different intervention: move work out of attention

The existing parent leaves FC1 dense and packs FC2 plus attention projections
at this budget. Two separately declared candidates instead preserved all
attention projections and packed both FFN projections. They used the same
OBS-initialized batch-exchange selection, LS solver, cached calibration data and
RIA partitions, without any trajectory-recovery update or gradient training.

| Uniform per-block allocation | FC1 retained input columns | FC2 retained input columns | WT PPL | C4 PPL | Full construction seconds |
|---|---:|---:|---:|---:|---:|
| FFN balanced | 512 / 768 | 1792 / 3072 | 36.09211 | 28.33048 | 57.50 |
| FFN input heavy | 384 / 768 | 2304 / 3072 | 39.61108 | 31.04043 | 45.39 |

Both are worse than the parent on both datasets. Each has exactly 3,888 decoder
tiles and 6,246 including the unchanged vocabulary matrix. Both retain the same
number of weight slots and selector bits as the parent, with fewer map bits
(534,528 versus 718,848). Storage differences are explicit; this is a matched
tile-work comparison, not identical physical wiring or measured latency.

These results reject the two tested uniform FFN-only recipes. They do not
exclude a nonuniform allocation, activation-aware joint fitting of FC1/FC2,
or another sparsity format. FC2 in this cheap screen still uses dense-input
moments even though packing FC1 changes its activations.

![All ten declared recipes](./figures/trajectory_followup/screen.png)

## Why a more accurate LS solve is not the missing implementation step

For a fixed support, target and calibration design, each row solves

`min_(u,b) mean((X u + b - y)^2) + lambda * ||u - anchor||^2`,

with removed coefficients fixed to zero and an unpenalized intercept.
Centering eliminates the intercept. A positive ridge makes the retained
coefficient system positive definite, so this quadratic has a unique minimizer.
The implementation uses a dual constraint projection to obtain that solution,
then fits the intercept for the FP16 weights actually stored.

Three independent targeted tests passed: an augmented rectangular least-squares
oracle with arbitrary targets and different row supports; exact dense-teacher
identity; and residual capture for both pre-norm and post-norm OPT blocks.
Runtime KKT and mask checks pass. This supports correctness of the tested
quadratic solve. It does not establish that its objective is a good surrogate
for language quality, nor that a better mask/target cannot exist.

Across the 84 affine row-matrix fits in the seven LS-based configurations, the
largest retained-coordinate relative KKT residual is 2.28e-6 before FP16
storage. The 32-sequence fits use 65,536 token positions. A packed FC2 row at
this budget still has 1,536 free coefficients plus its intercept: the two-input
group limits survivor choices, but LS fits the whole surviving row jointly.
It is not a regression using only two columns or two observations. Token
positions are correlated, so their count does not establish independent sample
size or guarantee generalization.

The 32-sequence teacher recipe reduced the sum of each block's immediate
calibration error before/after its own update by about 7.78%, yet worsened both
full-model PPLs. Those before/after sums use each recipe's evolving prefix;
they are not a common-parent end-to-end error comparison. A separate fixed-
endpoint diagnostic measures the parent and the 32/128-sequence teacher fits
on identical calibration and development text, as follows.

## Diagnostic: a smaller hidden error can generalize without improving PPL

This post-hoc analysis selected the parent, the 32-sequence teacher fit and its
exact 128-sequence counterpart (dense anchor, multiplier 0.01). It did not
select or fit another model. Both were measured on the same first 32 calibration
sequences and all 64 existing C4 development documents. Final-block error is
squared hidden-state error divided by dense hidden-state energy; logit KL is
`KL(dense || compressed)`. Every percentage below is a change relative to the
same parent on the same text; lower is better for all three metrics.

| Teacher fit | Text measured | Final-block error change | Teacher KL change | PPL change |
|---|---|---:|---:|---:|
| 32 sequences | Calibration | -47.00% | -40.55% | -3.52% |
| 32 sequences | Development | **-14.48%** | **-2.82%** | **+1.00%** |
| 128 sequences | Calibration | -34.68% | -22.54% | -1.05% |
| 128 sequences | Development | -25.70% | -12.98% | -0.14% |

The 32-sequence fit therefore has a reconstruction gain on new text as well,
while its language-model quality worsens. "The hidden error only improved on
calibration data" is false for this endpoint. This does not prove absence of
overfitting: the much larger calibration improvements and calibration/development
PPL reversal still indicate a generalization limitation.

Teacher KL averages log-probability differences over the teacher's vocabulary
distribution; token NLL scores the actual next token. Neither hidden MSE nor a
smaller average teacher KL guarantees lower observed token NLL. This experiment
illustrates that mismatch in this CC pipeline, consistent with prior work;
it does not establish a new general theory or population-wide effect.

Diagnostic C4 PPLs agree with the original full evaluations within 2e-6 in
absolute log ratio despite chunked log-softmax arithmetic. Per-window hidden
errors, teacher energies, NLLs, KL and token hashes are retained in the
[diagnostic record](./results/trajectory_diagnostic.json).

## Novelty and hardware boundaries

[The primary-literature review](./literature/trajectory_recovery_boundaries.md)
checks FLAP, GRAIL, the EMNLP 2024 reconstruction study and LaCo. Mean correction,
consumer LS, teacher matching, and sequential reconstruction already have
direct precedents. Different ridge choices are not a credible main novelty.
These runs are experimental tests of whether those tools rescue the existing
CC support at acceptable extra processing cost.

All compensation candidates preserve the original execution format and add no
inference parameters or operators: OPT already has the biases being updated.
All ten have the same modeled static-linear tile count. Charging the earlier
eligible alpha-2 macro area ratio gives `6246 * 1.02105924`, approximately
6,377.54 area-weighted tiles. That is a conditional cost screen; no new circuit
measurement, full-array schedule, power estimate or accelerated kernel was
produced here. Dense GEMM emulates the sparse computation during evaluation.

The largest recorded allocation across these runs is about **2,409 MiB**.
The local 6 GB RTX 3060 completed the campaign without rental. Extra GPU memory
would enable larger studies but would not turn the failed promotion tests into
positive evidence or establish novelty.

## Reproduction and evidence

The original four plans were frozen first; the four stability cells were frozen
only after observing the initial failures. The two allocation plans were frozen
before either allocation's new PPL was evaluated. Raw records are append-only;
all ten completed configurations are retained. Endpoint caches contain changed
weights, masks and, where needed, biases; the trajectory endpoints must be
applied on top of their recorded parent.

Run serially in the pinned validation environment with the existing model/data
caches. The preparation scripts intentionally refuse to overwrite frozen
launches. Completed configurations can be checked/reused by their runners.

```text
python validation/run_trajectory_recovery.py --launch validation/trajectory_screen_launch.json --index 0
python validation/run_trajectory_extension.py --launch validation/trajectory_extension_launch.json --index 0
python validation/run_ffn_redistribution.py --launch validation/ffn_redistribution_launch.json --index 0
python validation/diagnose_trajectory_generalization.py
python validation/summarize_trajectory_followup.py
```

Use indices 0-3 for each trajectory launch and 0-1 for redistribution. The
diagnostic refuses to overwrite its completed output. Audit verification checks
declared run counts, exact source/asset/snapshot/endpoint hashes, fixed masks,
group feasibility, tile counts and reconstruction of every PPL from raw NLLs.

- [Original protocol](./TRAJECTORY_RECOVERY_PROTOCOL.md), [stability extension](./TRAJECTORY_STABILITY_EXTENSION.md), [redistribution protocol](./FFN_REDISTRIBUTION_PROTOCOL.md).
- [Initial records](./results/trajectory_screen.jsonl), [extension records](./results/trajectory_extension.jsonl), [redistribution records](./results/ffn_redistribution.jsonl).
- [Audit and machine-readable summary](./results/trajectory_followup_summary.json), [fixed-endpoint diagnostic](./results/trajectory_diagnostic.json).
- [Research decision across previous and current directions](../ProposalC_Research_Status_2026-11-10.md).
