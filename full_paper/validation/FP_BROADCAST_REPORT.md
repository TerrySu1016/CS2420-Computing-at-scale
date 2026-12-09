# Integrated floating-point broadcast macro

Sixteen streaming FP16/FP32 receivers with a shared registered activation bank. Tall macro, free internal placement, Nangate45, ideal clock, global-route RC. No inter-column partial-sum schedule, SRAM, CTS, detailed route/DRC, power or silicon.

**This separate implementation study uses a common 10 ns constraint.** The earlier four [single-PE 5 ns failures](./FP_MAC_REPORT.md) remain unchanged. A passing result here is not evidence that the old 5 ns target was achieved.

All four designs use the same 150 by 2280 micrometer floorplan. Each RTL and mapped-netlist simulation checked 2,112 consecutive input cycles, 33,792 receiver outputs, pipeline alignment and reset. Identical activation registers were merged and the expected flop count was verified.

A separate selector-port test breaks the regular selector pattern in the original integration vectors: directed single-receiver changes and 512 independent random selector cycles use distinct finite lanes and multiply-by-one. Both compiled RTL and mapped simulators pass. This additional validation retains the original test vectors and measurement hashes.

| Alpha | Post-repair cell area (um^2) | Extra area vs own alpha-1 baseline | Register period requirement (ns) | Worst slack at 10 ns | Setup met? | Electrical violations |
|---:|---:|---:|---:|---:|---|---:|
| 1 | 77071.90 | 0.000% | 7.6383 | 2.3617 | True | 0 |
| 2 | 80413.13 | 4.335% | 7.4190 | 2.5810 | True | 0 |
| 4 | 81585.66 | 5.857% | 7.4872 | 2.5128 | True | 0 |
| 8 | 84899.75 | 10.157% | 7.6341 | 2.3659 | True | 0 |

![Integrated macro comparison](./figures/phase4/fp_broadcast.png)

The activation bank is physically shared, while selectors, weights and partial sums are independent per receiver. Arithmetic and distribution are measured in one design, so no areas from the previous separate studies are added. The ratio is specific to this 16-receiver macro and to synthesis sharing, including common logic; it is not a full-chip ratio.

The macro receives alpha FP16 words per cycle, plus per-receiver weights, selectors and partial sums. That interface is an explicit bandwidth requirement, not a demonstrated SRAM/controller schedule. Grouping metadata, activation address gathering, inter-column movement, integer array replication and unused operators still affect end-to-end cost.

Cells are free to move within a tall rectangular floorplan. No per-PE fences force the layout of a specific systolic column. The register requirement is inferred from setup slack with 50 ps uncertainty; it is not separately closed maximum-frequency timing. One placement is measured per design; the small nonmonotonic timing differences are not evidence of a repeatable frequency benefit from adding selectors. No clock tree, detailed routing, power, silicon or measured language-model speedup is reported.

[Declared protocol](../hardware/FP_BROADCAST_PROTOCOL.md) | [Machine-readable evidence](./results/fp_broadcast_summary.json) | [Original frontend study](./HARDWARE_FRONTEND_REPORT.md)
