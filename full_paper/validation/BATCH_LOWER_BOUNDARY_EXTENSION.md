# Symmetric lower-budget completion for batch-OBS packing

Declared on 2026-11-10 after all three moderate batch endpoints passed both
development quality gates, before opening independent calibration/evaluation.
The structural grid is being extended downward. The improved CC recipe must
receive the same opportunity; its earlier diagonal/RIA budget failures do not
establish the improved recipe's lower boundary.

Run the unchanged two-refit batch-OBS constructor on all development seeds
0, 1 and 2 at **0.775 and 0.80 for OPT-125M**, and **0.80, 0.825 and 0.85 for
OPT-350M**. Retain the completed 0.82 and 0.875 endpoints, respectively.
Reuse the original calibration moments, RIA pairs, per-layer KL scores and
allocation rule exactly. No new scoring evaluations, gradients, support
cleanup, precision changes or confirmation data are permitted. Construct
through the common main-construction implementation only after its real
development replay succeeds.

Execute all 15 additional endpoints regardless of intermediate outcomes.
Require every development seed to satisfy both original dense +10% limits for
a budget to enter the eligible cost frontier. Rebuild the complete actual-cost
frontier with all earlier direct alternatives and all new packed endpoints.
Also recompute the free-selection oracle and lossless unused-candidate service
sensitivity for these endpoints. The old frontiers and raw attempts remain
preserved; they are not overwritten or silently relabeled.

The lowest point must fail the all-seed eligibility rule before calling the
tested lower boundary bracketed. Otherwise declare a further extension before
independent recipe selection. Bracketing is over this discrete grid, not a
proof of monotonic quality or a global optimum. All failed and passing points
remain visible. The independent main freeze must pin this completed extension,
its source/endpoint audits and both actual and idealized execution frontiers.
