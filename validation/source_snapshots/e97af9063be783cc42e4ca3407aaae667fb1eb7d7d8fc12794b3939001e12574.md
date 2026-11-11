# Connected row-broadcast predecode extension

Declared before this implementation variant is run. Preserve every earlier
connected and row-broadcast circuit and result.

The previous 32-receiver bank shared deterministic FP16-to-recoded-FP32
conversion before the independent row selector. It was missing connected
partial-sum links, a propagated physical clock tree and final hold repair.
Apply exactly that implementation transformation to the connected row-broadcast
tile: decode every candidate once per column/row cluster, then let each PE
select its own 33-bit recoded value. Raw FP16 candidate registers, forwarding,
weight/selector configuration, FP32 partial-sum links and external timing remain
unchanged. No numerical support or weight changes are allowed.

Test both alpha=1 and alpha=2, at K=4 and K=8, using the same resources and
physical constraints as the earlier variants. Even though alpha=1 may already
benefit from synthesis common-subexpression elimination, explicitly implement
and measure it. The final baseline can choose the best direct implementation
among K=1/4/8 and both conversion placements. CC receives the same choices.
Do not select a deliberately weaker direct circuit as the denominator.

Require the same independent integer-oracle RTL and mapped checks, including
NaNs, infinities, subnormals, negative zero, nonzero incoming partial sums,
independent row selectors and irregular issue gaps. RTL checks also include
K=1 and an incomplete K=3 cluster, with unmodified historical K=1 vectors.
Conversion exception flags are unobserved in both original and new interfaces;
do not claim exception-flag equivalence for a future architecture that exposes
them. The selected recoded value and final numerical outputs must agree.

Run the common 10 ns, 5 fF, Nangate45 typical-corner, common-die CTS/global-route
flow and the same three final hold-repair passes. Serialize expensive synthesis
and physical work after the current row-broadcast campaign. If the common die
is no longer adequate, preserve the result and declare a matched-die rerun
before a cross-design comparison. No positive claim follows from mapped area
alone or from a flow that has timing/electrical violations.

This is common-subexpression sharing and a prior bank implementation applied
to a connected circuit, not a new pruning or broadcast algorithm. It can test
whether the earlier bank's apparent advantage survives real links, fanout,
clock-tree and routing costs. It cannot establish a routed 128-by-128 array,
whole-chip latency, SRAM/banking energy or silicon performance. Candidate
input traffic, selection metadata and issue calendars are unchanged; use the
same logical schedule and expose the small-macro scaling limitation.
