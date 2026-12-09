# Historical scale execution: reporting correction

The first secondary cost analysis completed all five historical layouts but
failed when reading the six-circuit broadcast summary: it expected design
fields `eligible` and `final_area_um2`, while that summary stores `area_um2`
and verifies eligibility through its source records. The original script and
[observed failure](results/scale13_execution_failure.json) remain available.
No model prediction, hardware measurement or confirmation document changed.

The v2 analysis reads the actual schema and verifies every source hash, final
timing/electrical pass, connectivity certificate and final-netlist identity.
It also uses a [CPU-only cost module](../hardware/generation_cost_core.py) so
this secondary analysis does not load the model libraries. The module caches
the issue calendar independently of row count. Both periodic and greedy
makespans contain the same row-fill term, so calendar selection is unchanged;
the exact ceil(rows/K) fill term and original preload model are restored for
each tile. Tests against the original executable equations pass for partial
row/column tiles, mixed/singleton groups, all three K choices, vocabulary and
final-query corrections, and attention work (three parameterized cases).

This is a reporting/resource correction, not a new dataflow, better schedule
or measured acceleration. The result remains secondary development evidence
from one calibration seed and historical FFN-only controls. Four connected
predecode circuits and the stronger new baseline grids are separate studies.
