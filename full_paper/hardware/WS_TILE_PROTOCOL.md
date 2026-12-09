# Connected weight-stationary tile: functional and physical extension

Declared 2026-11-10 before these circuits are simulated or synthesized.
The earlier shared-input receiver bank does not contain vertical activation
links and horizontal partial-sum links. Measure a connected tile explicitly.

## Fixed design and comparison

- Eight output rows by four physical columns: 32 PEs. Compare alpha 1 and 2.
- FP16 weights and activations, FP32 fused partial sums, round-to-nearest-even,
  unmodified Berkeley HardFloat arithmetic. Each active PE computes one FMA
  per clock; activations advance one row and sums one column per clock.
- Stationary weights and selectors load through one shift chain per column.
  Candidate activation lanes are registered at every vertical link. Every row
  has its own selector, and every column can receive alpha distinct inputs.
- Expose top activation links and right partial sums, so synthesis cannot
  remove boundary storage. Valid bits distinguish pipeline bubbles. Weight
  loading clears in-flight data. No global zero-skip or clock-gating claim.
- Independent integer IEEE oracle generates expected ordered FMA results,
  including nonzero incoming partial sums, signed zeros, subnormals, infinities,
  NaNs, random words, reconfiguration and finite streams at issue intervals
  1, 2 and 3. Verify every output bit and forwarded activation bit in RTL and
  in the mapped gate-level netlist. Exception flags are outside this test.
- Common Nangate45 typical library, synthesis target 10 ns. Preserve the
  mapped netlist, source hashes, vectors, tool versions and raw logs.
- Use one common square die for both circuits, sized from the larger mapped
  area at 25% utilization. Identical pin/timing constraints and two tool threads.
  Perform placement, clock-tree synthesis, global signal/clock routing and
  estimated parasitics. Include inserted clock cells in reported cell area.
  Preserve any routing or timing failure; a failure is not a passing result.

## Scope

This is a small connected macro, not a 128-square placed array or a fabricated
chip. It omits SRAM, input gather/addressing, global distribution, off-chip
traffic, detailed routing, power delivery and measured energy. Global-route
timing is an estimate. A 32-PE cost ratio cannot be asserted to scale unchanged
to 16,384 PEs. Report it alongside the independent cycle/service model and its
assumptions. The stronger graph baseline uses the same alpha-1 arithmetic.

The fixed stream schedule is the one in the executable array model. Hardware
time is the verified cycle count times a separately justified clock period;
do not carry over the older two-register standalone-PE latency unexamined.
