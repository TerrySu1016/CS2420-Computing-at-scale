# Bounded follow-up: compensation under changed activation trajectories

## Question and decision rule

The best current CC survivor rule improves PPL but still fails the +10% dense
quality gate at the 75% decoder-tile budget. Does compensation fail because it
fits local operators on pristine inputs rather than the inputs and residual
stream encountered by the compressed model? This study tests that explanation
without changing packing format, adding inference operators, or training with
gradients. It does not presume that another LS formula is novel.

Development uses existing WikiText-2 validation and phase-3 C4 development text.
All previous confirmation sets remain excluded from model selection. The fixed
support is the completed `obs_parallel` endpoint. No candidate changes its RIA
groups, survivor mask, attention weights, or tile counts. Existing FC2 biases
may change; both OPT models already have these biases.

## Initial declared screen

OPT-125M, seed 0, 75% decoder tile budget, first 32 sequences of the existing
128-sequence calibration sample. This is a development economy screen, not a
new independent calibration set. The original support was selected on all 128
sequences. Evaluate every declared candidate on the full two development sets:

1. `mean`: keep fitted weights, correct FC2 bias from dense-input mean error.
2. `dense_affine`: fixed-support affine LS on dense input/output trajectories.
3. `propagated_local`: sequential affine LS on compressed-prefix activations,
   targeting the original FC2 operator on those same activations.
4. `teacher_block`: sequential affine LS on compressed activations, targeting
   dense FC2 output plus dense-minus-student FFN residual. This fits the block
   sum before any final normalization and handles pre/post-norm OPT separately.

For all LS fits, minimize mean squared output error plus
`lambda * ||U - W_original||_F^2`, with `lambda = .01 * mean(diag(E[xx^T]))`.
The intercept is unpenalized. Masks stay fixed. No clipping, result-dependent
damping, or undocumented retries are permitted. Record calibration block error
before and after, but never use calibration error alone as a success criterion.

The current `obs_parallel` endpoint is the explicit historical starting control;
its provenance, weights and exact full-model development results are verified.
An additional dense run is unnecessary if the evaluation token hashes and dense
reference match. Code and a source-hashed launch are frozen before model scores.

## Promotion, fair comparison, and stopping

Promote at most one recipe: it must lower PPL on both development datasets and
reduce geometric-mean PPL by at least 2% versus the starting endpoint. Select the
lowest geometric mean; ties favor less preprocessing time. A screen failure is
a negative result for this declared recipe family, not a proof that CC is
impossible. Do not open-endedly scan damping or repeatedly relabel development
data as confirmation.

If promoted, rerun with all 128 calibration sequences and a second fixed seed,
and give the same recovery to a physically narrowed channel-pruning baseline at
a hardware-cost-matched budget. Include the original and recovered controls.
Then check transfer to OPT-350M. Freeze exact configurations and endpoints before
reserving a new document-disjoint confirmation set. A final positive claim needs
a paired new-document interval below ratio 1, consistent seed directions, and
explicit quality-gate and cost results. Stronger within-gate claims require the
unrounded +10% dense criterion to pass; improvement alone is insufficient.

A useful result must survive the strong baseline, not merely improve CC in
isolation. If advantages disappear after equal recovery, retain this as a
baseline correction and discontinue the compensation-only novelty direction.
If needed, one separately declared mechanism-driven extension may follow a
negative screen; its results must remain labeled adaptive development.

## Execution costs and limitations

Report complete additional calibration/recovery time separately from the
historical support-construction cost, plus peak GPU allocation and model/data
hashes. Start on the local 6 GB RTX 3060; no paid resources are authorized here.
Hidden-state buffers are reused, and endpoint files contain changed layers only.
No disk-heavy activation corpus is retained.

Use the existing 2.105924% alpha=2 macro-area increment only as a conditional
static-linear cost screen, including the vocabulary/output projections. It is
not measured latency, energy, or a complete input-delivery implementation.

Bias compensation, local reconstruction, sequential recovery, and teacher
alignment all have prior art (FLAP, GRAIL, the EMNLP 2024 reconstruction study,
and LaCo). Inspect primary methods before making novelty claims. New deployment
logic is not justified merely to distinguish the method from existing work.
