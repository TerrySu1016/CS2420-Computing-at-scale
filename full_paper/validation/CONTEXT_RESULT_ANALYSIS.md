# A real quality improvement, with the comparative claim still open

At the fixed aggressive CC support, 4,194,304 recovery input tokens with
2,048-token context produce WikiText PPL **31.60261** and C4 PPL **24.97950**.
Both are within the unchanged +10% dense-PPL limits. The WikiText margin is
only 0.08050 PPL, so this is a narrow development pass.

The matched 512-token context arm has PPL **32.11614 / 25.19477**. Both arms
use the same input-token values, scored next-token positions, initial mask,
optimization steps and fixed-support training. Both teacher and student use
the arm's context, so their teacher probability distributions differ across
arms. Longer context changes their available history and positional exposure,
and costs additional attention computation. This experiment measures the
pipeline change, without isolating these mechanisms from each other. See the
[target interpretation](CONTEXT_TARGET_INTERPRETATION.md).

![Completed context pilot](figures/context_recovery/context_effect.png)

On the 64 separate C4 development documents, the long/short PPL ratio is
**0.991456**, with a paired document-bootstrap 95% interval
**[0.988072, 0.994013]**. This supports a conditional C4 improvement for the
one constructed model. It is a descriptive analysis after observing these
development endpoints, not an independent confirmatory test. WikiText windows
are not treated as independent documents. No interval over calibration seeds
is claimed.

The four equal-context controls were triggered by the predeclared rule:
fine FFN pruning, KL-allocated FFN pruning, coupled head/FFN pruning, and
SliceGPT at the matched execution width. Their recovery uses the same data,
targets and updates. They must finish before claiming that CC is better.

This result uses gradient-based teacher recovery. It cannot support a claim
of zero-data or no-retraining compression. The current 8-by-4 physical costs
and logical execution contract still need to be applied, and the reserved
independent calibration/confirmation data remain unopened.

[Complete pilot audit](CONTEXT_RECOVERY_REPORT.md) |
[Paired numerical analysis](results/context_paired_analysis.json) |
[Frozen controls](CONTEXT_CONTROL_PROTOCOL.md) |
[Vector figure](figures/context_recovery/context_effect.svg)
