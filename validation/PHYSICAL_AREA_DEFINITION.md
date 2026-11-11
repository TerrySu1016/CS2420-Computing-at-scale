# Exact meaning of the reported physical area

The hardware catalog's historical `final_area_um2` field is copied from
`physical.cell_area_um2` after clock-tree insertion, routing-related repair
and final hold repair. It is the sum of standard-cell instance areas,
including inserted cells. The runtime verifier explicitly checks this equality.
It is not a minimized macro bounding box or a measured chip die area.

All ten physical runs deliberately use the same 796 by 796 micrometer die
boundary (633,616 square micrometers), Nangate45 typical library and 10 ns
target. Fixed whitespace helps control the physical comparison. It does not
prove that the best alpha=1 or alpha=2 design has an optimal footprint or
identical routing demand at a smaller footprint. The area values 149,909.354
and 153,500.354 square micrometers therefore imply a **2.395% standard-cell
instance-area premium**, not a demonstrated 2.395% silicon-footprint premium.

This compares the best complete alpha=2 and alpha=1 implementations, which
use different input-control variants. It includes registers, distribution,
selection and physical repair differences; it is not an isolated single-mux
area measurement. Earlier shorthand about a "selector premium" refers to
this whole connected-implementation difference.

The frozen numerical metric is unchanged:

`post-repair standard-cell instance area * modeled logical cycles`.

For compatibility, historical JSON keys such as
`macro_area_times_logical_cycles` and `final_macro_area_um2` retain their
original names. Final records additionally state the area definition and
provide explicit standard-cell aliases. They must not be quoted as measured
whole-chip area, throughput or energy. The final manuscript uses A_cell.

Also report the modeled cycle ratio by itself. Because the measured small
circuits fit the same outer boundary and target clock, this ratio describes
the fixed-footprint execution sensitivity under that imposed layout. Neither
ratio is an optimized same-area full-array comparison: the physical circuit
has 8 by 4 cells while the logical schedule has 128 by 128 cells, and global
array wiring, memories, controllers and other corners remain unmeasured.

This note clarifies the field provenance and claim scope. It does not change
any area measurement, schedule, prior launch, quality result or ranking under
the originally declared numerical metric.

## Oracle area assumption

The free-selection oracle grants CC the selected measured direct design's
standard-cell area. This is an optimistic reference within the measured
implementation family, **not a proven lower bound on every possible circuit**.
An exclusion inferred from this oracle is conditional on that area floor as
well as the fixed arithmetic, tiling and execution assumptions. If a future
implementation reduces total cell area below the direct reference, these
oracle numbers do not exclude it. The final paper must say "even with zero
selector premium at the measured direct area" rather than assert an
architecture-independent impossibility result.
