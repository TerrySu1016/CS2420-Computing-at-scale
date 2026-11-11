# Joining the complete development evidence

Wait for both three-seed batch-selection families, the full 350M and 125M
head/FFN grids, all ten connected physical implementations and their final
netlist certificates. Retain the independent Icarus check of all 96
combinational cell tables (42,732 four-state input combinations).

Each method/budget must pass the same +10% dense-PPL limits on both development
datasets for every seed. This is a common quality constraint, not identical
PPL between every pair. Both platforms independently choose one eligible
recipe/budget and circuit minimizing worst-seed area times cycles for each
declared workload. Never pick different recipes or circuits per seed.

Keep batch-OBS as the primary survivor-rule transfer (125M at 0.82, 350M at
0.875). Also report the previously frozen descriptive 350M frontier, which
includes original CC and diagonal OBS. If a primary family fails quality,
report it as ineligible instead of replacing it silently. The 125M join uses
the saved operator shapes; optional producer-cleanup cost must not inherit
those PPL scores without a changed-shape deployment check.

For every pair, retain all seed costs and all alternative choices. If the CC
macro is larger, additionally report how much equal additional serial work
would erase a positive margin. This diagnostic covers only common omitted
cycles, not SRAM area or unequal nonlinear work. Both the physical/logical
geometry mismatch and unmeasured global costs remain explicit.

This analysis selects no independent-test winner and opens no reserved data.
Its source is sealed before the pending model families finish. A subsequent
final lock must name the primary workload, hardware, method/budgets, controls,
uncertainty family and pass/fail rules before independent construction starts.
