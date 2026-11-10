# Quality-matched hardware payoff: what the evidence permits

This report joins the verified development frontiers, the fresh OPT-125M confirmation and the integrated 16-receiver hardware study. It reports conditional bounds; it does not report measured model latency, energy or a completed chip.

## Keep two comparisons separate

1. **Same provisioned chip.** Both models run on the same CC-capable array. Selector area and the available clock are shared costs; switching a layer to channel pruning does not recover silicon. Compare schedules and model quality.
2. **Separately provisioned implementations.** Compare a direct-input design with a CC-capable design. Charge selector/broadcast area globally, including during layers that do not use CC. Equal PE count and equal chip area are different constraints.

Let T_ref and T_CC be measured quality-matched block tile counts, U unchanged linear tile work, R additional CC stall/gather work in the same time units, q the global clock ratio, and a a provisioned area ratio. Under equal time per tile, valid input delivery and continuously divisible PE throughput:

- Fixed PE count: S = q (T_ref + U) / (T_CC + U + R).
- Equal PE-array area approximation: S_area = (q/a) (T_ref + U) / (T_CC + U + R).
- To exceed target s, require R < (q/a)(T_ref + U)/s - T_CC - U (use a = 1 for fixed PE count). Equality gives break-even, not a speedup.

The area formula excludes fixed chip area, discrete array dimensions, memory, nonlinear operators and resource sharing outside the measured macro. U below includes only the vocabulary head and OPT-350M embedding projections. Other common work can further reduce end-to-end gains.

With different schedules, use S = q (T_ref + U + R_ref) / (T_CC + U + R_CC). The screen below assumes reference scheduling is included in the baseline. Equal tile counts do not imply equal runtime: method-specific input and partial-sum traffic may differ. A negative or zero allowance rules out positive net extra work only under the stated screen, not every possible dataflow or compiler implementation.

## Development frontiers

Each selected point must satisfy the PPL limit on both datasets for every one of the three development seeds. Only measured points are selected, with dense fallback. Both grids were adaptively refined; they are not continuous optima.

| Model | PPL limit | Channel block tiles | CC block tiles | Unchanged linear tiles | Extra-work allowance, equal clock / PE count | Ideal linear-only speedup |
|---|---:|---:|---:|---:|---:|---:|
| OPT-125M | +5% | 4608 | 4608 | 2358 | 0.0 | 1.00000x |
| OPT-125M | +10% | 4404 | 4404 | 2358 | 0.0 | 1.00000x |
| OPT-350M | +5% | 18432 | 18432 | 1636 | 0.0 | 1.00000x |
| OPT-350M | +10% | 18432 | 16576 | 1636 | 1856.0 | 1.10191x |

## Against the uncompressed reference

Compression can save work relative to dense while still losing to a stronger compressed baseline. This table uses the same selected quality limits and includes unchanged linear work. It assumes a common clock and zero extra stalls. The last column additionally extrapolates the macro area ratio to a separate equal-area CC implementation. These are conditional linear-work ratios, not observed acceleration; dense itself has no pruning quality loss.

| Model | Allowed PPL loss | Channel / dense ideal speedup | CC / dense ideal speedup | CC / dense equal-area screening |
|---|---:|---:|---:|---:|
| OPT-125M | +5% | 1.08269x | 1.08269x | 1.03770x |
| OPT-125M | +10% | 1.11535x | 1.11535x | 1.06901x |
| OPT-350M | +5% | 1.00000x | 1.00000x | 1.00000x |
| OPT-350M | +10% | 1.00000x | 1.10191x | 1.05613x |

## Fresh OPT-125M check

Both fresh seed point gates passed, by method: **{'cc_sensitive': True, 'graph_sensitive': True}**.

The predeclared comparison's confirmed extra-work allowance is **0** tile units. A null allowance means one or both frozen pipelines failed the required quality gate; it is not zero-cost evidence. Individual document intervals and gate crossings remain in the [confirmation report](./PHASE4_CONFIRMATION_REPORT.md). OPT-350M has no fresh confirmation in this campaign.

## Hardware-informed screening, with explicit extrapolation

The measured 16-receiver alpha-2/direct-input cell-area ratio is **1.043352**. Both designs met this study's common 10 ns setup and electrical checks: **True**. This uses the integrated macro only, without adding areas from the earlier separate designs. The original single-PE 5 ns failures are retained.

The table below asks a conditional question: if the complete PE array had this macro area ratio, a common clock, perfect continuously divisible utilization, and the already measured model quality, how much extra CC work could it tolerate at equal PE-array area? These assumptions have not been established for a full chip.

| Model | PPL limit | Conditional extra-work allowance at equal area | Conditional speedup if R = 0 |
|---|---:|---:|---:|
| OPT-125M | +5% | -289.44 | 0.95845x |
| OPT-125M | +10% | -280.97 | 0.95845x |
| OPT-350M | +5% | 0.00 | 1.00000x |
| OPT-350M | +10% | 1022.16 | 1.05613x |

Zero or negative allowance rules out positive additional work under that stated scenario. A positive allowance identifies a region worth implementing; it is not evidence that an actual input schedule fits within it. Clock-ratio scenarios 1.00/0.99/0.98/0.95 are preserved in the JSON as sensitivity analysis, not measured chip clocks.

If the selected CC option is the dense fallback, it contains no packed groups: a separately provisioned implementation can use the direct-input design, so its area ratio is one. This whole-model fallback does not refund selector area in individual graph layers of a chip that still needs CC elsewhere.

![Conditional area-adjusted development curves](./figures/phase4/payoff_screen.png)

The figure applies the macro area ratio to the CC linear-work curve as an explicit screening assumption at equal clock and zero additional stalls. Its C4 intervals condition on the three development pipelines. The table above, rather than the mean curve crossing, applies the required all-seed, both-dataset quality gate.

## Input-delivery requirement

For a packed column group g, let u_g be the number of distinct original inputs selected by any receiver. Then 1 <= u_g <= alpha. Delivering one packed column per cycle requires u_g available input words for that column, or a prefetched schedule that supplies the same throughput. With p word reads per cycle and no overlap, delivery needs at least ceil(u_g/p) cycles. A buffer does not create sustained read bandwidth. Finite prefetch, cross-column reuse and banking require a specified schedule rather than assuming this bound is the achieved latency.

The integrated test drives alpha FP16 words per cycle into a shared bank. It validates selection and arithmetic after those words arrive; it does not implement the gather addresses, bank conflicts, SRAM access energy or DRAM path. Channel pruning can also shrink activations between FFN layers, while CC generally keeps the original input dimensions. Equal weight work does not erase this difference.

The mixed-candidate prototype currently minimizes tile work. It must not be presented as a validated routing-aware optimizer until actual candidate schedules supply the missing costs. The generic mixed-allocation idea is credited to prior work.

[Refined OPT-125M evidence](./REFINED_CURVES_REPORT.md) | [OPT-350M evidence](./OPT350_REFINED_REPORT.md) | [Integrated hardware](./FP_BROADCAST_REPORT.md) | [Machine-readable bounds](./results/payoff_summary.json)
