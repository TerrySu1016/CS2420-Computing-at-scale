# Exact-grid filtering correction

The first runner stopped before loading a model or computing a schedule:
the historical archive contains an additional seed-0 graph point at 75%,
outside the declared nine-budget, three-seed graph grid. Its count assertion
correctly rejected 37 candidates instead of 36. The failed record and frozen
source are retained. Version 2 explicitly filters graph candidates to the
already declared grid. No protocol endpoint, quality outcome or cost formula
changes; the historical 75% outcome remains in its original ledger.
