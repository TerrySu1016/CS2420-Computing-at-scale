# One bounded adaptive extension: sample coverage and reconstruction stability

The four initial 32-sequence recipes failed the declared promotion rule. Their
full development scores were observed before this extension. In particular,
teacher-block fitting reduced the sum of within-block calibration errors by
7.78%, but worsened both development PPLs. This is a generalization warning,
not proof of overfitting as the only cause. The starting support used 128
sequences, so the smaller refit sample is also a concrete confound.

This is the single mechanism-driven extension permitted by the original
protocol. Use all 128 original calibration sequences and teacher-block targets
for exactly four configurations: a 2-by-2 factorial of ridge anchor
(`dense original`, `current compressed`) and ridge multiplier (`0.01`, `0.1`).
The 0.01/dense cell repeats the initial teacher recipe at full sample coverage.
The other cells test whether anchoring to the already useful compressed solution
and stronger shrinkage prevent destructive refitting. No blending, clipping,
layer selection, or further damping search is allowed after these scores.

All cells retain the same parent support, attention weights, packing groups,
tile count, and existing bias parameterization. All use OPT-125M, seed 0,
75% decoder tile work, full WikiText validation and the same C4 development set.
The intercept is unpenalized. The objective is centered affine least squares
plus `eta * mean(diag(E[xx^T])) * ||U - anchor||_F^2`, constrained to the fixed
support. The current-compressed anchor is captured before updating each block.

Use the original promotion rule: both PPLs must improve over `obs_parallel`,
and their geometric mean must improve by at least 2%. If multiple qualify,
choose the lowest mean log-PPL, with additional recovery time breaking ties.
Any promoted recipe still needs the second seed, equally recovered strong
channel baseline, second model and fresh-document confirmation. If none
qualify, stop this fixed-support FC2 affine-compensation family. Do not call
that a proof against all column combining or against recovery training.

All four plans and source/asset hashes are frozen before the new evaluations.
The first screen's launch, sources and raw records stay unchanged. Report all
eight results, sample sizes, calibration-error diagnostics, runtime and memory.
This extension remains adaptive development; it supplies no independent
confirmation interval and does not authorize spending on a rental GPU.
