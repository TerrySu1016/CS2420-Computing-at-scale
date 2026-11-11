# Resolve the 125M structural boundary at finer cost spacing

Declared before independent calibration or evaluation, after the completed
125M head/FFN grid shows that 0.82 fails its all-seed quality gate while 0.85
passes. This 3% interval is larger than the best measured selector area
premium (about 2.4%). A favorable CC result must not rely on this coarse gap.

Reuse the exact original head/FFN candidate tables on all seeds 0/1/2, adding
retentions **0.825, 0.830, 0.835 and 0.840**. Use the same discrete allocator,
LS compensation, original calibration moments, model precision and both
development PPL loaders. No new candidate scoring, recovery or support
cleanup is allowed. Execute all twelve endpoints, even if an early point
passes. Preserve every original grid point and failed attempt.

Run after the already queued lower CC family to preserve one-GPU execution.
The final independent freezer must use the augmented direct frontier; these
points cannot be omitted because they reduce or reverse the CC margin. The
scope remains the tested discrete grid, not globally optimal pruning.
