# Shared-selection macro screen

Before new synthesis: 32 streaming receivers, alpha 1 at k=1 as the direct
baseline; alpha 2 at k=1,4,8,16,32. One independent dynamic selector per k
adjacent receivers. Common alpha-word input bank, independent FP16 weights and
FP32 partial sums. Existing unmodified HardFloat arithmetic and two-register
latency. Shared selector registers, muxes and activation conversion may be
merged by synthesis; no area saving is imposed by the report.

Run directed and independent randomized group selectors with finite and IEEE
edge operands. Compare every output against the independent FMA reference,
including reset and pipeline drain, in RTL and mapped-cell simulations.
Check flop count: 16*alpha + 80*rows + ceil(rows/k)*log2(alpha).

Use the same Nangate45 library and a single common 25%-density rectangular
floorplan sized from the largest mapped design. Same 10 ns ideal clock,
global-route parasitics and no electrical violations. Record all six cases,
including timing failures. No CTS, detailed route, power, SRAM, full array,
gather schedule or clustered-row output network is included. Area ratios only
support a screening model; do not extrapolate k-fold full-chip improvements.
