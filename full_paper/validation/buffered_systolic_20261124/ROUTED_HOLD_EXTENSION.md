# Routed hold-closure extension

The first completed dense global-route estimate meets the 10 ns setup target
(+2.740332 ns) but violates hold by 0.028457 ns. Its result is retained and is
not presented as timing-clean hardware. This extension is declared before the
CC routed result and before running this repair.

After the initial run completes and backs up, resume from each saved ODB and
SDC. Keep the same library, clock, I/O constraints, die, placement and existing
clock tree. Rebuild global routes, estimate their parasitics, then invoke hold
repair with a 0.05 ns margin on BOTH designs. Legalize added cells and reroute.
If either design still has negative setup or hold slack, report that failure;
do not silently change the clock, remove constraints, or drop the failing case.
All added cell area is charged. This is timing closure, not a new CC algorithm.

Both post-repair physical netlists must then pass the same full 72-case
functional vectors. This additional check is justified because physical
optimization changes the netlist. Initial mapped/RTL checks remain retained.
The post-repair netlist simulation has zero-delay cells; physical timing still
comes from static analysis with global-route parasitic estimates, not SDF
simulation, detailed-route signoff, fabricated silicon, or an FPGA.

Use the existing CPU VM and disk after its first automatic stop, without
rerunning the model or original synthesis. Before restart, reduce its maximum
run duration to the unused part of the original two-hour wall-time envelope;
the original absolute deadline is 2026-11-24T07:08:16Z. Retain a guest deadline,
final backup and shutdown. No extra GPU or unrelated VM is started.
