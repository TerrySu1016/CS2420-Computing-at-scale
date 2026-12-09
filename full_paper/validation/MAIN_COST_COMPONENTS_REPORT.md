# Main cost: ordered sensitivity components

This report transforms every frozen cost record without changing quality or task decisions. Primary and prespecified secondary comparator roles remain separate. Ranges below are the observed spread of seeds 5/6/7, not confidence intervals.

The selected opportunity workload is `prefill_128_b256`. Ratios below one favor CC. The primary cost multiplies measured standard-cell instance area by modeled logical cycles. Cycle-only imposes equal area; the free-selection oracle is synthetic.

| Model | Comparator role | CC / direct budget | Actual cost ratio | Cycle-only ratio | Oracle ratio |
|---|---|---|---:|---:|---:|
| opt-125m | primary | 0.82 / 0.825 | 1.03257--1.03518 | 1.00841--1.01096 | 1.00436--1.00690 |
| opt-350m | primary | 0.875 / 0.875 | 1.03282--1.03561 | 1.00866--1.01138 | 1.00508--1.00780 |
| opt-125m | secondary | 0.82 / 0.85 | 1.00914--1.01163 | 0.98553--0.98796 | 0.98157--0.98400 |
| opt-350m | secondary | 0.875 / 0.9 | 1.00641--1.00873 | 0.98286--0.98513 | 0.97937--0.98164 |

The identity `a*c - 1 = (a - 1)*c + (c - o) + (o - 1)` decomposes excess cost in a specified order. The following terms are percentage points of the direct cost.

| Model | Comparator role | Ordered area term | Ordered service term | Oracle remainder |
|---|---|---:|---:|---:|
| opt-125m | primary | 2.41560--2.42171 | 0.40484--0.40637 | 0.43629--0.69000 |
| opt-350m | primary | 2.41618--2.42272 | 0.35801--0.35920 | 0.50754--0.78040 |
| opt-125m | secondary | 2.36078--2.36661 | 0.39565--0.39673 | -1.84274---1.60043 |
| opt-350m | secondary | 2.35440--2.35982 | 0.34872--0.35000 | -2.06251---1.83585 |

Ranges of different terms need not have extrema at the same seed; add terms only within a raw row. The terms are not independently measured components. The remainder contains all endpoint differences retained by the oracle, not only arithmetic. Neither the equal-area scenario nor the oracle certifies a new physical implementation. The 8-by-4 physical circuit / 128-by-128 logical schedule remains a cross-scale sensitivity.

[All 144 rows](results/main_cost_components.json) | [Frozen quality and task decisions](MAIN_CONFIRMATION_REPORT.md) | [Break-even targets](MAIN_BREAK_EVEN_REPORT.md) | [Reporting protocol](MAIN_COST_COMPONENTS_PROTOCOL.md)
