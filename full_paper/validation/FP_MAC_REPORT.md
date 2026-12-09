# Single floating-point PE: arithmetic anchor

Single registered streaming FP16 x FP16 + FP32 PE, not a full array. HardFloat Release 1, Nangate45, ideal clock, global-route RC. No CTS, detailed routing, SRAM, power, physical broadcast array or silicon measurement.

**The 5 ns target failed for all four versions, including the direct-input baseline.** All four RTL and mapped-netlist simulations passed 13,072 exact-oracle vectors each. Functional success does not mean the design meets the intended clock.

| Alpha | Mapped area (µm²) | Post-repair area (µm²) | Area increase vs alpha 1 | Register period requirement (ns) | 5 ns setup met? | Electrical violations |
|---:|---:|---:|---:|---:|---|---:|
| 1 | 4793.320 | 4953.984 | 0.00% | 6.8705 | False | 0 |
| 2 | 4997.608 | 5157.474 | 4.11% | 6.8992 | False | 0 |
| 4 | 5194.714 | 5362.826 | 8.25% | 7.0953 | False | 0 |
| 8 | 5749.590 | 5914.244 | 19.38% | 7.1895 | False | 0 |

The period requirement is extracted from register-to-register setup slack at the declared constraint, including 50 ps uncertainty. It is not a separately closed timing result at a new clock. The arithmetic path requires a different pipeline or slower operating target; no constraint was relaxed to call these runs passing.

![Single-PE area and timing](./figures/phase4/fp_mac.png)

The selector overhead is modest relative to this particular arithmetic implementation at alpha 2, and rises with fan-in. The unchanged five-nanosecond failure demonstrates why a selector-only timing result cannot establish array frequency. A redesigned arithmetic pipeline can change these ratios.

This design includes registered activation inputs, selector, weight, FP32 partial sum and result. It does not use the same register boundary as the isolated 128-receiver frontend. Do not add the two complete areas: shared registers/control and physical context would be double-counted. Only a combined array design can establish a calibrated whole-array percentage.

The oracle uses integer significands and exact exponent alignment, with one nearest-even rounding to FP32. Edge cases cover subnormal operands, signed zeros, cancellation, infinities and canonical NaNs. Exception flags are omitted and not checked; the test is not exhaustive IEEE certification.

[Protocol](../hardware/FP_MAC_PROTOCOL.md) · [Machine-readable evidence](./results/fp_mac_summary.json) · [Separate frontend report](./HARDWARE_FRONTEND_REPORT.md)

Arithmetic IP: [Berkeley HardFloat Release 1](https://www.jhauser.us/arithmetic/HardFloat.html), John R. Hauser, copyright 2019 The Regents of the University of California. The unmodified archive and its BSD license are preserved in the pinned local dependency.
