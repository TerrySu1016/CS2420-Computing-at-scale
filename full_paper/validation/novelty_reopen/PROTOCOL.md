# Reopened one-shot CC mechanism screen

Date: 2026-11-11. Development only. The completed main confirmation remains
unchanged and is not evidence for any newly selected recipe.

## Question and candidate

Can a small, fixed set of output rows carry most of the benefit of independent
input selection? Within each contiguous block of eight output rows, let e rows
retain independent 1:2 choices, while the other 8-e rows share one choice for
each existing paired group. Every row retains exactly the same number of
weights. Exception identities are fixed across all groups in a row block.
No gradient, finetuning, recovery updates or evaluation-driven mask fitting.

This changes selection capacity rather than the number of retained weights.
It is a candidate restriction and experiment, not an established novel method.
The logical selection count is (e+1)/8 for e<8, and one for e=8. The exception
row identities additionally require metadata. Actual area does NOT follow this
ratio automatically; input fanout, placement, scatter and timing must be charged.
Arbitrary exception positions require a realizable static row mapping. The
screen restores original output order numerically and claims no free residual
stream permutation or measured acceleration.

## Prior-art boundary

- [VENOM, SC 2023](https://htor.inf.ethz.ch/publications/img/castro-sc23.pdf)
  already combines a shared vector-level candidate set with independent row
  choices and second-order Transformer pruning. Inspected primary paper.
- [Tile-wise and hybrid sparsity](https://arxiv.org/html/2402.10876v1) explicitly
  introduces TEW: a tile-wise pattern plus a small element-wise fraction. Thus
  regular computation with exceptions is not new. Inspected primary text,
  especially Sections III and VI.
- [Thanos](https://arxiv.org/abs/2504.05346) and its
  [author explanation](https://ivanilin.org/projects/thanos/) are an additional
  novelty risk: preserving important rows and adaptive block masks exist.
  The OpenReview PDF fetch hit a browser challenge. Do not claim exhaustive
  comparison to that submission without reading an accessible primary version.
- Earlier project pair-basis transforms, shared selection, row clustering,
  ordinary LS, OBS masks and global budget allocation are already explored.

The possible distinction is fixed density with a physically budgeted set of
independently selecting rows, constructed without gradient recovery. Whether
that distinction is useful or publishable remains unestablished.

## Frozen bounded experiment

Use only existing development calibration seed 0 and the old 64-document C4
development set (first eight documents for local reconstruction). These are
NOT new independent confirmation data. Do not open main-confirmation endpoints,
reserved documents, or seeds 5/6/7 for fitting or selecting this candidate.

Models and prespecified FC2 probes:

- OPT-125M: blocks 0, 5, 11.
- OPT-350M: blocks 0, 11, 23.

Retain 62.5% of FC2 input columns in every probe, rounded exactly to the existing
128-column grid (1920 and 2560). This is a per-projection budget, not a whole
model compression ratio. Keep existing RIA pairs and select active pairs using
the existing magnitude-times-activation proxy. All alternatives use identical
groups and counts.

1. Report isolated-pair proxy for e=0,1,2,4,8 and uniform e=2. Greedy exceptions
   minimize the remaining shared-pair objective plus independently selecting
   freed rows. Cross-pair correlations are absent from this proxy.
2. For e=0,2,8 and uniform e=2, perform exactly one fixed-support anchored LS
   solve with eta=0.01, using the existing implementation. Also evaluate the
   stronger established OBS-initialized two-fit CC control. Its extra solve is
   reported and never presented as matched preparation cost.
3. Evaluate calibration and old-development input reconstruction NMSE using
   full cross moments, after storing weights in FP16. Record fixed-support KKT
   diagnostics where available, runtimes, masks, model/data/source hashes and
   failed attempts. No end-to-end PPL or hardware conclusion from local NMSE.

## Continue/stop rule declared before results

The e=2 candidate has 3/8 as many logical selectors per combined group. Promote
it to a separately frozen whole-model pilot only if it closes at least 80% of
the strict-sharing versus independent one-fit held-out NMSE gap in at least
four of six probes, with at least two probes per model, and its held-out NMSE
is no more than 1.25 times independent one-fit CC in every probe. If the strict
gap is nonpositive, count that probe as nonpassing rather than divide by it.
Also report comparison with the stronger two-fit CC; passing this screen alone
does not establish superiority to that control. Failure is a stop for this
specific restriction, not proof that all one-shot CC mechanisms are dead ends.

Future paper-level evidence requires a costed implementation, coupled
head/FFN controls, whole-model quality, multiple calibration seeds, a second
architecture and genuinely new confirmation data after recipe selection.
GPU rental is not needed for this bounded screen.
