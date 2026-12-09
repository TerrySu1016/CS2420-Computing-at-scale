# Systolic implementation and measured operating limits

Area-time combines global-route cell-area estimates with clocked functional cycles at the common 10 ns target. Same implemented 4x12 macro; no memory area/service, CTS, power, silicon or full-model latency.

## Matched activation bandwidth

The same cap is imposed on **original** FP16 activation words each clock. Paired columns consume two words per issue; singleton and dense columns consume one. All cases consume 48 original words per token. A conflict-free feeder is assumed; no bank-conflict or DRAM model is hidden in the cycle count.

| Words/clock | Tokens | Dense cycles | LC cycles | LC c=1 cycles | LC c=1 area-time/dense |
|---:|---:|---:|---:|---:|---:|
| 6 | 1 | 60 | 57 | 54 | 1.0651 |
| 6 | 8 | 116 | 113 | 110 | 1.1222 |
| 6 | 32 | 308 | 305 | 302 | 1.1604 |
| 6 | 128 | 1076 | 1073 | 1070 | 1.1769 |
| 12 | 1 | 60 | 57 | 54 | 1.0651 |
| 12 | 8 | 88 | 85 | 82 | 1.1028 |
| 12 | 32 | 184 | 181 | 178 | 1.1449 |
| 12 | 128 | 568 | 565 | 562 | 1.1710 |
| 24 | 1 | 60 | 57 | 54 | 1.0651 |
| 24 | 8 | 88 | 78 | 75 | 1.0086 |
| 24 | 32 | 184 | 150 | 147 | 0.9455 |
| 24 | 128 | 568 | 438 | 435 | 0.9063 |

The original issue-interval-1 result corresponds to a common cap of 24 words/clock, sufficient for paired columns. At 12 words/clock the packed pair tile issues every second clock. This exposes why fewer MAC columns do not guarantee a similar end-to-end speedup.

## Integrated physical macro

| Format | Cell area (um^2) | Setup slack (ns) | Area / dense |
|---|---:|---:|---:|
| Dense | 232609.3 | 2.795 | 1.0000 |
| LC, shared c | 296664.7 | 2.625 | 1.2754 |
| LC, c=1 | 275283.7 | 2.712 | 1.1835 |

## Sharing over rows

Column sweep status: **completed**. These one-column macros include MACs, coefficient/configuration registers, selectors and LC arithmetic. They exclude full-array SRAM and cross-column fabric.

Their row partial-sum alignment pipeline is a boundary cost. In the connected multi-column array that pipeline is shared across columns. Do not multiply the single-column area ratios into a wider-array cost estimate; the 48-PE area-time comparison uses its own complete implementation.

| Rows | Format | Area (um^2) | Area / CC | Slack (ns) |
|---:|---|---:|---:|---:|
| 4 | dense | 19691.2 | 0.9830 | 3.021 |
| 4 | CC | 20032.2 | 1.0000 | 2.857 |
| 4 | LC c=1 | 25424.5 | 1.2692 | 2.679 |
| 4 | LC shared c | 27822.0 | 1.3889 | 2.567 |
| 16 | dense | 78864.2 | 0.9674 | 2.789 |
| 16 | CC | 81524.2 | 1.0000 | 2.977 |
| 16 | LC c=1 | 95869.6 | 1.1760 | 2.679 |
| 16 | LC shared c | 100396.1 | 1.2315 | 2.782 |
| 128 | dense | 640767.4 | 0.9645 | 2.137 |
| 128 | CC | 664372.8 | 1.0000 | 2.594 |
| 128 | LC c=1 | 764554.0 | 1.1508 | 2.274 |
| 128 | LC shared c | 788782.0 | 1.1873 | 2.126 |

## Source evidence

Post-physical-netlist functional replay: **completed**. This audits buffer insertion and cell resizing using the existing independent array vectors; it is zero delay, not SDF timing simulation.

- [Counters and area-time values](bandwidth_area_time.csv)
- [Machine-readable analysis](hardware_analysis.json)
- [Per-cycle workload manifests](bandwidth/manifest.json)
- [RTL and mapped replay](bandwidth/result.json)
- [48-PE physical implementation](array_physical/result.json)
- [Post-physical-netlist replay](array_postphysical/result.json)
- [Sharing-row sweep](column_cost/result.json)
