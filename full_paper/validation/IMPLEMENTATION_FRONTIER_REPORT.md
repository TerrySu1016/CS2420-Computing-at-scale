# Connected implementation frontier with an optimized direct baseline

All ten declared implementations completed RTL/mapped checks and physical flows. Only final timing/electrical-closed designs are eligible. Every circuit uses the same die, library, clock, load, CTS/routing and final hold-repair settings. Source and final-netlist identities were audited.

| Family | K | Alpha | Final area (um^2) | Setup (ns) | Hold (ns) | Eligible |
|---|---:|---:|---:|---:|---:|---|
| one_hop | 1 | 1 | 156754.864 | 2.724087 | 0.050478 | True |
| one_hop | 1 | 2 | 162815.940 | 2.745211 | 0.050170 | True |
| broadcast | 4 | 1 | 152585.846 | 2.518179 | 0.050184 | True |
| broadcast | 4 | 2 | 157210.256 | 2.532817 | 0.050320 | True |
| broadcast | 8 | 1 | 149909.354 | 2.370880 | 0.050404 | True |
| broadcast | 8 | 2 | 155184.932 | 2.516297 | 0.050337 | True |
| predecode | 4 | 1 | 152333.412 | 2.583569 | 0.050064 | True |
| predecode | 4 | 2 | 154517.804 | 2.671425 | 0.050116 | True |
| predecode | 8 | 1 | 150580.738 | 2.530556 | 0.050317 | True |
| predecode | 8 | 2 | 153500.354 | 2.615275 | 0.050017 | True |

## Fixed-quality development sensitivity

For each workload, both platforms choose one design minimizing their worst cost over the three old development seeds. The direct platform may use the original dense model. Candidate and baseline choose independently; a weaker direct circuit is never retained merely to favor CC. Ratios below one favor CC in the area-times-cycles metric.

| Workload | Input words/clock | Direct design | CC design | Paired ratio range | All three favorable |
|---|---:|---|---|---|---|
| prefill 128 | 64 | broadcast_k8_a1 | predecode_k8_a2 | 1.059485 to 1.060636 | False |
| prefill 128 | 128 | broadcast_k8_a1 | predecode_k8_a2 | 1.013831 to 1.014102 | False |
| prefill 128 | 256 | broadcast_k8_a1 | predecode_k8_a2 | 0.991175 to 0.991307 | True |
| prefill 2048 | 64 | broadcast_k8_a1 | predecode_k8_a2 | 1.081258 to 1.081901 | False |
| prefill 2048 | 128 | broadcast_k8_a1 | predecode_k8_a2 | 1.063321 to 1.063874 | False |
| prefill 2048 | 256 | broadcast_k8_a1 | predecode_k8_a2 | 1.000734 to 1.000979 | False |
| decode 128 | 64 | broadcast_k8_a1 | predecode_k8_a2 | 0.993449 to 0.993452 | True |
| decode 128 | 128 | broadcast_k8_a1 | predecode_k8_a2 | 0.993449 to 0.993452 | True |
| decode 128 | 256 | broadcast_k8_a1 | predecode_k8_a2 | 0.993449 to 0.993452 | True |
| decode 2048 | 64 | broadcast_k8_a1 | predecode_k8_a2 | 1.001779 to 1.001781 | False |
| decode 2048 | 128 | broadcast_k8_a1 | predecode_k8_a2 | 1.001779 to 1.001781 | False |
| decode 2048 | 256 | broadcast_k8_a1 | predecode_k8_a2 | 1.001779 to 1.001781 | False |

## Scope

This joins a measured 8-by-4 physical macro to a 128-by-128 logical schedule. It is a scaling sensitivity, not a routed full array or measured whole-chip acceleration. It omits SRAM/banking, calendar control, global wiring, output buffering and energy. Timing uses a typical corner and global-route parasitics. Mapped-netlist simulation precedes CTS/repair; the final buffered netlists were not separately formally proved.

The quality frontier still uses the older CC and FFN-only graph recipes. New survivor rules, stronger OPT-350M head/FFN controls and independent confirmation can move that frontier. A favorable row here is conditional evidence; it is not a completed paper main result. Broadcast and shared conversion are established implementation techniques.

[Numerical audit](results/implementation_frontier_summary.json) | [Execution interpretation](EXECUTION_BOUNDARY_ANALYSIS.md) | [Corrected workload costs](STRONG_CONTROL_SCHEDULE_REPORT.md)
