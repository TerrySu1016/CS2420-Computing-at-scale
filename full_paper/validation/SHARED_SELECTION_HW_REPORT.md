# Shared-selection macro measurements

32 streaming receivers with one shared activation bank in a common wider macro; signal global-route RC, ideal clock with its physical net excluded, free internal placement. No CTS/clock-wire cost, detailed route, memory/controller, gather scheduling, full array or measured model speedup.

All six configurations are included, including any timing or electrical failures. Each RTL and mapped netlist checks 2,112 input cycles and 67,584 receiver outputs using independent group selectors and distinct per-receiver operands.

| alpha | Shared rows k | Cell area (um2) | Area overhead | Setup slack (ns) | Electrical violations | Eligible |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 1 | 156776.41 | 0.000% | 0.0633 | 0 | True |
| 2 | 1 | 160632.88 | 2.460% | 2.5390 | 0 | True |
| 2 | 4 | 163153.49 | 4.068% | 0.5381 | 0 | True |
| 2 | 8 | 163103.49 | 4.036% | -0.0428 | 0 | False |
| 2 | 16 | 159894.73 | 1.989% | 1.1839 | 0 | True |
| 2 | 32 | 159400.50 | 1.674% | 0.9731 | 0 | True |

The area denominator is the newly measured 32-receiver direct-input baseline. Do not combine these ratios with the old 16-receiver baseline.
Before any completed physical result, the flow was refined to skip only the ideal clock net. Assertions verify that no data net crosses the skipped fanout cutoff. All eight original/control circuits use the same refined flow. The first incomplete all-net invocation and its partial log are retained; see [the physical-flow refinement](../hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md).
The tall 146 by 4,424 um direct-input baseline then failed global routing with congestion (GRT-0116). That failure is retained. All reported cases instead use the common 284 by 2,216 um wider reference bank, declared before any packed-circuit physical result or D quality evaluation. This does not establish feasibility of the failed tall column; see [the wider-bank protocol](../hardware/SELECTION_BANK_LAYOUT_PROTOCOL.md).
One selector per k rows reduces dynamic selector bits, but full-macro area also includes arithmetic, registers, conversion, fanout repair and routing. These measurements do not establish a 1/k full-chip area law.
The rectangle is a common 25%-density floorplan sized from the largest synthesized case. Cells are free to move; no per-PE placement fences constrain a specific systolic layout.
The interface assumes alpha ready FP16 activations plus per-receiver weights and partial sums. Supplying those inputs and placing outputs are not a demonstrated memory schedule.
There is one physical implementation per case. Small timing differences are not a repeated maximum-frequency measurement.

![Measured area and timing](figures/directions/shared_selection_hardware.png)

[Protocol](../hardware/SHARED_SELECTION_PROTOCOL.md) | [Raw hashes and measurements](results/shared_selection_hw_summary.json)
