# A bounded test of nonuniform token issue times

Declared 2026-11-10 before the model-level schedule experiment. The original
schedule uses the smallest feasible integer initiation interval. That is a
valid implementation, not a proof that every feasible wavefront must have a
constant interval. Test whether idle gaps can be reduced without changing any
weight, support, group map or arithmetic order.

For column arities a_c and binary token-start calendar x_t, input demand is
d_t = sum_c a_c x_(t-c). Require d_t <= B at every cycle. Tokens still move
one row and one column per clock. Choose monotonically increasing starts by
greedily admitting the earliest next start whose entire column-injection
footprint fits the residual port capacity. Also retain the original constant
interval schedule and choose the shorter feasible calendar. This is a simple
scheduling heuristic, not an optimality theorem or a broad novelty claim.

Verify every cycle's input limit, exactly one execution per token/PE and
activation/partial-sum token alignment with an independent clocked execution.
Test finite streams and dense, fully paired and mixed-arity tiles. Baselines
receive the same scheduler and fallback. Keep the original array, groups,
preload contract and scalar-FMA latency. No cross-tile overlap or multicast
is introduced. Any original input-volume impossibility bound still applies.

If a nonuniform calendar is selected, charge one stored start bit per cycle
through its last start, rounded to 16-bit words, serialized through the same
128-word preload port. The unchanged periodic option needs no calendar table.
Count this metadata in the choice between schedules. Token/address counters,
calendar distribution, SRAM banking and a physical controller are not priced
by this logical experiment; no net accelerator win follows automatically.

The first model experiment uses exactly the existing dense, CC and two graph
initializers from the unique-data study. It introduces no PPL evaluation and
does not turn their static-cost match into a same-quality comparison. Any
promising scheduling result still needs the quality-matched second-model
frontier, RTL event-pattern checks and controller cost before promotion.
