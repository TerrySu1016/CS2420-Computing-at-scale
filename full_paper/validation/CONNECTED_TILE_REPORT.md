# Connected CC hardware: valid arithmetic, insufficient K=1 cost margin

The alpha=1 and alpha=2 8-by-4 connected tiles both pass exact RTL and mapped
arithmetic/forwarding checks. Under the same 796 um square die and 10 ns
clock target, both now pass setup, hold and final electrical checks after
the declared post-route repair extension. Clock trees and repair buffers
are included. The final alpha=2 cell-area premium is **3.8666%**.

| Design | Cell area (um²) | Cells | Setup slack (ns) | Hold slack (ns) |
|---|---:|---:|---:|---:|
| alpha=1 | 156754.864 | 125399 | 2.724087 | 0.050478 |
| alpha=2 | 162815.940 | 127987 | 2.745211 | 0.050170 |

The original flow repaired hold using placement estimates, but left a small
post-route hold violation. Those original results are retained. The extension
resumes the saved databases and applies identical fixed repair passes to both
designs; the added cells are charged in the table. It does not change arithmetic
precision or synthesis settings. The input/weight format is FP16, with ordered
FP32 fused accumulation; it is not the original CNN bit-serial MX design.

## Comparison with the fixed OPT-350M development frontier

The strongest positive logical allowance among the tested prefill/decode
workloads is about 3.33%, below this macro's premium. Thus importing this
measured premium into the declared logical cost model yields no positive
area-normalized result at the +10% quality frontier. A start-calendar controller
has not been priced and cannot be counted as free in a final accelerator.

| Workload | Context | Input words/cycle | Allowed premium | Area-normalized CC/graph cost |
|---|---:|---:|---:|---:|
| prefill | 128 | 64 | -2.152% | 1.06151 |
| prefill | 128 | 128 | 1.513% | 1.02318 |
| prefill | 128 | 256 | 3.330% | 1.00519 |
| prefill | 2048 | 64 | -4.321% | 1.08557 |
| prefill | 2048 | 128 | -3.377% | 1.07496 |
| prefill | 2048 | 256 | 2.270% | 1.01561 |
| decode | 128 | 64 | 3.194% | 1.00652 |
| decode | 128 | 128 | 3.194% | 1.00652 |
| decode | 128 | 256 | 3.194% | 1.00652 |
| decode | 2048 | 64 | 2.267% | 1.01564 |
| decode | 2048 | 128 | 2.267% | 1.01564 |
| decode | 2048 | 256 | 2.267% | 1.01564 |

This joins a measured **small-macro** premium to a **128-by-128 logical**
schedule. It is a sensitivity calculation, not a measured routed 128-by-128
array, chip throughput, or universal impossibility proof. The same typical
corner and fixed clock are used; maximum frequency and multi-corner signoff
were not measured. SRAM/banking, global wiring, controller, nonlinear work,
output buffering and finite partial-sum merge bandwidth remain outside this
macro. No energy result is claimed. Physical repair uses the implementation
tool's standard semantics; parent mapped simulation does not constitute
formal equivalence of the final physical netlist.

## Functional evidence

Each alpha passed 1,224 FP32 output checks under the original vectors and
1,600 additional output checks under irregular issue calendars, along with
forwarded FP16 word checks. Special values, nonzero incoming partial sums,
configuration/reset and consecutive/gapped tokens are covered. An independent
Icarus full-netlist cross-check resolved the earlier Verilator testbench
scheduling artifact; failed attempts remain preserved.

The lossless row-broadcast K=4/8 variants are a separate ongoing implementation
study. They must receive the same timing repair and baseline options before
being compared. No claim of an accelerator win is made here.

- [Audited numbers](results/connected_tile_summary.json)
- [Post-route extension](../hardware/POST_ROUTE_HOLD_EXTENSION.md)
- [Simulation diagnosis](../hardware/WS_GATE_DIAGNOSTIC_REPORT.md)
- [Logical scheduling results](APERIODIC_SCHEDULE_REPORT.md)
- [Original MX input contract](literature/original_mx_input_contract.md)
