# Complete the lower structural-quality boundary

Declared 2026-11-10 before the additional endpoints are constructed. This is
development, using seeds 0/1/2 and the existing development datasets. The
independent calibration seeds 5/6/7 and reserved C4 evaluation remain closed.

The first completed 350M head/FFN endpoint at retention 0.90 has WT/C4 PPL
23.730282725908385 / 20.324414652647942. Both are comfortably below dense +10%.
Consequently the original 0.90/0.925/0.935/0.95 grid stops while the baseline
still passes. It cannot establish the minimum passing structural cost.

Evaluate **0.80, 0.825, 0.85 and 0.875**, for all three development seeds,
without changing their existing candidate scores, LS, head ranking, allocation
objective, data or evaluation arithmetic. Reuse the exact completed score
tables from the original head/FFN run. Each additional point saves its physical
decoder state, actual shapes, remaining heads and per-window losses. Complete
all points even when an earlier point fails the quality limit. A family is
eligible only when all three seeds pass both dense +10% limits. If the lowest
point passes, report the boundary as open and declare a further extension
before making any minimum-cost claim.

The original results and frozen launches remain unchanged. The added frontier
must be joined to the same ten certified hardware implementations. A separate
extended audit supersedes the original grid for final recipe selection; it
must retain all original alternatives and the fixed batch-OBS development
interpretation. This extension may remove an apparent CC advantage.

No independent confirmation launch may be frozen until the boundary extension,
original development family and full construction replay have completed.
The GPU runner waits for the existing replay queue, then executes serially.

This is a deliberate strengthening of the comparator after a development
observation, not an independent test, a new CC algorithm or a numerical repair.
