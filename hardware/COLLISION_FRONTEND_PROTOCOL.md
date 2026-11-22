# FP16 collision-code frontend feasibility measurement

Frozen before synthesis/placement results. Compare two ordinary 2:4 groups,
four full sum/difference pairs, and two rich plus two axis-only pairs, all
mapping eight FP16 inputs to four selected FP16 words per receiver row.
Full coding has eight shared FP16 pre-adders, budgeted coding four; both
sum and difference outputs are rounded to FP16 RNE before selection.

Use existing pinned Berkeley HardFloat Release 1 with its RISC-V NaN behavior,
Nangate45 typical library, Yosys, and OpenROAD. Three pipeline stages, independent
per-lane receiver enables, rows 16 and 128, 5 ns clock and 5 fF output loads.
Common die per row count from the largest mapped design and port perimeter,
fixed before physical results. Ideal clocks and global-route parasitics only;
retain timing/electrical violations and incomplete attempts. No full-chip
area, energy, detailed-route/CTS/hold certificate or measured GPU speed claim.

Independent integer arithmetic oracle for FP16 add/subtract; explicit survivor
lists for 2:4. RTL and mapped simulation must complete all 768 declared cycles,
including edge pairs, random inputs, independent row choices, resets and enables.
Exception flags are not exposed. This is targeted, not exhaustive IEEE testing.

Pairing/permutation is assumed supplied at the input boundary; this cost is NOT
measured here. Selectors are streamed and registered, not backed by a measured
metadata SRAM. No MAC arithmetic is included. Report the complete frontend
areas and slack for all three modes; never call a frontend ratio a system ratio.
Build products live on C: through WSL because D: is nearly full; old artifacts
remain intact. Final reports and source identities stay in the repository.
