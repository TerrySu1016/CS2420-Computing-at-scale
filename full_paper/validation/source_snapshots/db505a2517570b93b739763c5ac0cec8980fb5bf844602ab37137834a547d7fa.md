# Post-route hold repair extension

The original connected alpha=1 flow completed with positive setup slack but
reported a -0.01 ns minimum hold slack after global routing. Its result remains
preserved and is not classified as timing closed. Placement-only hold repair
is insufficient for a final global-route estimate.

Apply this extension to both original alpha variants and all row-broadcast
variants under the same original die, clock, library, and I/O constraints.
Resume each saved physical database; do not rerun or alter synthesis, mapped
functional validation, placement seeds or compression quality. Reconstruct
global routing, estimate parasitics, and perform at most three fixed repair
passes with 0.05 ns setup and hold margins. Each pass uses incremental routing,
legalized placement, then a new global-route parasitic estimate. Repair
electrical violations under the same slew/capacitance margins as the parent.

Always preserve the final area, cell count, setup/hold slack, route log and
electrical-check output, whether successful or not. Require nonnegative final
setup and hold slack and no reported electrical violations before claiming
timing closure under this estimated-parasitic flow. Report all variants, not
only the lowest overhead. This remains global-route estimation at the typical
Nangate45 corner, without detailed-route signoff, SRAM, energy or silicon data.

The added buffers and cell resizing must enter the compared area. The parent
and extension databases/netlists have distinct provenance. Parent mapped
simulation does not establish formal equivalence of a changed physical netlist;
post-route buffer insertion follows the implementation tool's standard flow.
