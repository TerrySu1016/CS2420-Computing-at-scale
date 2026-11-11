# Lossless row-cluster broadcast implementation study

Declared 2026-11-10 before launching this variant. This is an implementation
study, not a claim that broadcast or semi-systolic arrays are novel.

## Question and fixed comparison

Can broadcasting candidate activations to a small cluster of adjacent output
rows reduce the extra hardware cost of CC without constraining its numerical
support? Test cluster sizes K=4 and K=8 on the existing 8-by-4 connected tile,
each with alpha=1 and alpha=2. Preserve the original K=1 circuits and results.
Both the dense/structural comparator and CC receive the same implementation
options. A final cost comparison must allow each method its best feasible K;
optimizing only CC is not an eligible result.

Every PE keeps its own weight and selector. Candidate words advance through a
register once per row cluster, rather than once per row. Horizontal FP32
partial sums still advance one PE per cycle. Thus the row-r input and incoming
partial sum are delayed by floor(r/K), and its final result appears at
start + floor(r/K) + columns - 1. No weights, groups, selection bits, or FMA
order change. This does not implement the earlier shared-support k constraint.

Weight/selector configuration still shifts through all rows, and takes the
original number of configuration clocks. At the final incomplete cluster,
candidate words are registered before forwarding through the top boundary.
Internal fanout, buffering, clock-tree and route effects must be measured.
The candidate input port width and total input words remain unchanged.

## Validation and physical constraints

Use the same HardFloat FP16-input/FP32 fused arithmetic and exact independent
integer oracle as the original tile. Check reset, configuration, nonzero
incoming partial sums, NaNs/infinities/subnormals, 1/17/33 tokens, and regular
and irregular issue gaps. Keep independent row selectors. Require bit-exact
RTL and mapped-netlist output and forwarded-word checks for every variant.
K=1 must reproduce the old vectors and pass the same logical checks.

Map all four new variants using the existing Yosys/ABC/Nangate45 settings.
Use the existing OpenROAD flow, propagated CTS, 10 ns target, 5 fF output load,
and common square die sized from the maximum mapped area across K=1/4/8 and
alpha=1/2. This matches the original K=1 die if its area remains maximal.
If a new design requires a larger die, retain the existing results and run a
separately declared matched-die extension before cross-K physical comparison.
Report setup/hold slack and electrical violations explicitly. A completed
tool flow alone is not timing closure. Global-route estimates do not equal
detailed-route signoff or measured silicon.

## Cost scope and rejection rules

The existing tile has a parallel left and right port for every output row.
Clustering changes output burst timing and does not price an output SRAM or
gather buffer. Any logical model using the shorter fill latency must preserve
this boundary-port assumption and separately expose missing banking costs.
Do not extrapolate an 8-by-4 layout directly into a routed 128-by-128 chip.
Do not claim a 1/K reduction in the entire selector overhead: only candidate
pipeline storage is structurally reduced, and fanout may offset that saving.
If alpha=2 still exceeds a workload's cost allowance, that workload remains
unprofitable under the measured macro sensitivity model.

## Prior-art boundary

Sarangi's *Architectures for Machine Learning*, Chapter 14, pp. 724–727
([public chapter](https://www.cse.iitd.ac.in/~srsarangi/advbook/chapters/ml-archs.pdf)),
explicitly discusses broadcast, semi-systolic arrays, retiming, and broadcast
RC/fanout limits. These concepts are established. Our earlier shared-bank and
predecode experiments also used broadcast, but did not include the connected
horizontal partial-sum links and physical clock tree of this experiment.
The candidate contribution is a measured quality/service/implementation
boundary for CC, not the general broadcast architecture.
