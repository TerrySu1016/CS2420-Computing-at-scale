# Activation conversion before independent selection

The control moves deterministic FP16-to-recoded-FP32 conversion to the shared activation bank, before each row independently selects its input. It preserves the raw FP16 interface, rounding, arithmetic, registers, reset and two-register latency. No mask or model weight changes.
Both new cases pass the independent arithmetic vectors in RTL and mapped-cell simulation (2,112 cycles and 67,584 receiver outputs per case per simulation). This is a circuit implementation comparison, not a new sparse format or a new algebraic identity.

| Implementation | alpha | k | Absolute area (um2) | Setup slack (ns) | Eligible |
|---|---:|---:|---:|---:|---|
| original | 1 | 1 | 156776.41 | 0.0633 | True |
| original | 2 | 1 | 160632.88 | 2.5390 | True |
| original | 2 | 16 | 159894.73 | 1.1839 | True |
| original | 2 | 32 | 159400.50 | 0.9731 | True |
| original | 2 | 4 | 163153.49 | 0.5381 | True |
| original | 2 | 8 | 163103.49 | -0.0428 | False |
| predecoded | 1 | 1 | unavailable: routing failed | unavailable | False |
| predecoded | 2 | 1 | 160078.00 | 0.0314 | True |

Common denominator: **original direct input, 156776.41 um2**. The lowest eligible absolute direct-input area is used, so the baseline can benefit from the implementation change too.

| Architecture k | Selected implementation | Global area ratio |
|---:|---|---:|
| 0 | original | 1.000000 |
| 1 | predecoded | 1.021059 |
| 16 | original | 1.019890 |
| 32 | original | 1.016738 |
| 4 | original | 1.040676 |

All eight circuits attempt the exact same floorplan dimensions and 10 ns target. Seven finish physical measurement; the predecoded direct control fails global routing with GRT-0116. Its routed area and final timing are unavailable, and it is excluded. Timing failures and electrical violations are also excluded from the selected profiles but remain visible above.
These are measurements in the common 284 by 2,216 um wider receiver-bank macro. The earlier 146 by 4,424 um direct baseline failed with routing congestion; its record remains in the original-control directory. The wider layout was declared before any packed-circuit physical outcome or D quality evaluation, and is not proof that a tall systolic column can route.
All eight use the same signal-route-only refinement, with assertions that only the ideal clock net is skipped. Physical clock wires, clock buffering and their congestion/area effects are unmeasured; see [the declared refinement](../hardware/SELECTION_PHYSICAL_V2_PROTOCOL.md).
Area is a whole-macro provisioning cost. A layer that happens to use dense or graph-pruned weights does not remove the selector hardware from a shared accelerator.
Wider internal recoded wires and their fanout repair are included by placement/global-route measurement. CTS, detailed routing/DRC, power, SRAM and input-gather scheduling remain unmeasured.
Moving a deterministic conversion before selection is a standard implementation transformation. The research evidence here is its measured effect on the payoff screen; no end-to-end speedup is claimed.
![Common area comparison](figures/directions/predecode_control.png)

[Protocol](../hardware/PREDECODE_CONTROL_PROTOCOL.md) | [Raw evidence and selected profiles](results/predecode_control_summary.json) | [Original six circuits](SHARED_SELECTION_HW_REPORT.md)
