# Proposal C: research decision after eleven further experiments

## Current decision

Retain the cheaper OBS-parallel selection as the CC baseline and retain the
equal-recovery quality-versus-cost question as the strongest research direction.
Stop the tested affine-LS refinements and the two uniform FFN-only allocations.
The new fixed 1M recovery combination gives a modest development improvement,
but does not meet the predeclared practical gate. No tested recipe in this
round earns promotion to a larger campaign.

This is a bounded research decision, not a proof that every form of column
combining is impossible. Nor is the project publication-ready. The useful
progress is a better recovery starting point, a directly measured failure of
reconstruction metrics to predict quality, and explicit reasons to stop several
otherwise tempting searches.

## New work completed

Eleven candidate pipelines were evaluated: four compensation targets, four
full-calibration stability cells, two different FFN allocations, and one
fixed-budget recovery combination. A separate diagnostic compared three fixed
endpoints on calibration and development text; those reused endpoints are not
additional independent candidates.

| Direction | New evidence | Decision |
|---|---|---|
| Mean correction and alternative affine targets | All four 32-sequence candidates worsen both development PPLs. | Stop these recipes. |
| More calibration and stronger anchoring | All four 128-sequence cells improve slightly; the best geometric gain is 0.7444%, with about 69 additional seconds. | Below the fixed 2% promotion threshold; stop this parameter family. |
| Preserve attention and pack both FFN projections | At identical 3,888 decoder tiles, the two candidates give WT/C4 PPL 36.0921/28.3305 and 39.6111/31.0404, versus parent 34.3188/26.1620. | Reject these uniform allocations. |
| Cheap OBS support followed by fixed 1M recovery | WT/C4 improve from the original recovered CC's 33.9664/25.8357 to 33.3247/25.3541 under the same schedule. Both stronger area-budget graph controls are beaten. | Retain a modest development finding; practical promotion fails. |

The compensation and allocation methods use calibration without gradient
training. The last row explicitly uses gradient recovery and must not be called
zero-shot or retraining-free. All results above use the same WT validation and
C4 development samples; none is a new independent confirmation.

## What the best new result means

The recovery combination uses exactly 1,048,576 input tokens, 1,046,528 next-token
targets and 256 successful updates. Data order, optimizer, clipping, dropout
seed and training-loop code match the old CC and both stronger channel controls.
Only retained decoder linear weights are trained. The comparison matches tokens
and updates, not training FLOPs.

The roughly 1.9% PPL gain over old recovered CC is useful, but it remains below
the predeclared 2% geometric improvement criterion. More decisively, its WT PPL
is about 15.70% above dense; C4 is about 8.96% above dense. Only the latter
passes the +10% gate. The quality tolerance has not been rounded or relaxed.

CC uses 6,246 static-linear tiles including the vocabulary matrix. Applying
the earlier eligible alpha-2 macro area ratio gives approximately 6,377.54;
the stronger channel controls receive 6,366. This conditional hardware budget
is much fairer than comparing against uncompensated deletion, but still does
not measure complete-array latency, power or input-delivery stalls.

## The clearest new diagnostic

For the 32-sequence teacher-block fit, final-block hidden error falls 14.48%
on development text and teacher-logit KL falls 2.82%, yet PPL rises 1.00%.
Thus the numerical reconstruction improvement itself transfers to new text,
while next-token prediction quality does not. Calling the entire effect
"calibration-only hidden-error overfitting" would be inaccurate. Overfitting
can still contribute: calibration gains are much larger, and calibration PPL
improves while development PPL worsens.

The LS implementation passes an independent rectangular-design oracle and
pre/post-norm residual checks. Its largest measured retained-coordinate KKT
residual is 2.28e-6. The two-input grouping constraint chooses which weights
survive; LS fits the entire surviving row jointly, not just two numbers.
For the fixed quadratic objective there is no missing iterative solve that
obviously explains the poor result. Changing the objective, support or data
could matter, but is a different hypothesis.

## What remains from earlier confirmed work

- The cheap selection study confirmed approximately 1.46% and 3.11% lower PPL
  than score-based CC on a separate document set at two budgets, across two
  fixed calibration pipelines. It is an improved baseline, not a new generic
  pruning algorithm.
- Earlier equal-recovery experiments confirmed a 3.75% hybrid-versus-strong-
  channel quality advantage on fresh documents in one pipeline. They did not
  pass every dense-quality gate. That confirmation belongs to those frozen
  endpoints; it cannot be transferred to this round's new endpoint.
- Strict row-shared selectors, the larger-model scale extrapolation and the
  globally charged mixed allocator already have important negative boundaries.
  A new LS formula does not overturn their measured limitations.

These findings are compatible: flexible packing can preserve more quality than
a particular strong channel-pruning recipe, while still failing the stricter
quality-and-cost requirements needed for a useful deployment point.

## Professor's questions and paper position

We still have not shown that Transformers are intrinsically easier to combine
than CNNs. A controlled comparison across architecture, sparsity, compensation,
data and recovery is missing. LS compensation also applies to CNNs; the
primary-method review of GRAIL provides a direct example. Calibration-based
one-shot processing uses data and a pretrained model, even when it uses no
gradient updates. It is not evidence of zero-data compression.

The defensible paper question remains **When does post-training column combining
pay off on systolic arrays?** A credible contribution would be a strong, fair
answer about quality, execution cost and failure boundaries. LS, teacher
matching, mean compensation, channel permutation and generic mixed allocation
already have prior art. This round does not establish a new sparsity format or
new reconstruction principle.

Do not claim a publishable method or spend on a broad scaling campaign based
on this round alone. Any next experiment needs a materially different
hypothesis and a frozen decision rule. The unresolved promising branch is
recovery and generalization under equal cost; a new diverse recovery corpus,
multiple fixed pipelines, another model family and executable-array validation
remain untested requirements, rather than assumed future successes.

## Resources and stopping boundary

The local 6 GB RTX 3060 completed all eleven candidates. The no-gradient
campaign peaked at about 2,409 MiB of PyTorch allocation. The recovery run's
exact memory and elapsed time are in its report. No GPU was rented and no
external spending occurred. Renting a larger GPU to repeat these failed
small-model LS sweeps is not justified by the evidence.

The stopping decision applies to the tested supports, targets, ridge settings,
uniform allocations and fixed 1M recovery schedule on OPT-125M at 75% decoder
tile work. It is not a mathematical lower bound over all masks or algorithms,
and single-pipeline development failures do not establish a population-wide
impossibility. All failures and modest improvements remain visible. No new
holdout was consumed to search for a more favorable story.

## Evidence

- [Ten no-gradient experiments, numerical checks and mechanism diagnostic](./validation/TRAJECTORY_FOLLOWUP_REPORT.md).
- [Fixed 1M recovery composition and strong historical controls](./validation/CHEAP_RECOVERY_REPORT.md).
- [Machine-readable no-gradient audit](./validation/results/trajectory_followup_summary.json) and [recovery audit](./validation/results/cheap_recovery_summary.json).
- [New primary-literature boundaries](./validation/literature/trajectory_recovery_boundaries.md).
- [Previous cheap-selection confirmation](./validation/CHEAP_SELECTION_REPORT.md) and [previous four-direction decision](./ProposalC_Directions_Research_Decision.md).
