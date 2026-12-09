# Perfect-service execution oracle

Declared on 2026-11-10 before independent calibration or evaluation. This is
an optimistic sensitivity analysis, not a proposed circuit or a main measured
cost. It supplements the actual ten-circuit implementation frontier and the
lossless unused-candidate service audit.

For each saved CC endpoint, retain its packed column counts, output rows,
128-by-128 tiling, layer order, attention heads, common operators, final-query
optimization, weight preload, and clock. Grant arbitrary row-dependent input
selection for free: each packed column receives its already-selected input,
even when different rows require different original inputs. Charge one input
word per packed column, no selector or group-map preload, and the selected
direct macro's area. This is more permissive than an ordinary systolic input
broadcast. It deliberately need not be physically implementable.

During development, compare all three seeds of the 125M batch endpoint and
350M diagonal/batch endpoints with the strongest quality-eligible direct
frontier at every declared workload. Report the quality eligibility separately
from cost. Select the oracle's best eligible direct circuit before confirmation.
During confirmation, use the previously frozen direct circuit per workload;
never select a circuit after reading independent quality results.

If even this oracle is more expensive, selector and input-service improvements
alone cannot rescue that endpoint within this fixed tile, arithmetic, preload,
and serial-operator contract. This does not exclude different quality endpoints,
quantization, arithmetic formats, tilings, overlap, batching, memory hierarchies,
or architectures. It is not a universal impossibility proof for column combining.
If the oracle wins, the gap is opportunity, not an achieved acceleration.

No quality data are newly evaluated. The oracle does not alter deployed weights,
and its intentionally synthetic operator dimensions must never be supplied to
model execution. Tests cover unchanged dense execution, preserved tile/head
counts, partial tiles, removed metadata/input charges, and unchanged common work.
