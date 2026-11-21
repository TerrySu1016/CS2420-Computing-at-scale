# Overlapping candidate chains: bounded one-shot development screen

Date: 2026-11-11. Separate follow-up to the failed fixed-row exception screen.
All six exception probes failed their declared gate. Their results remain
unchanged. This protocol changes the mechanism, not that gate.

## Mechanism and exact scope of novelty

For ordered inputs (a,b,c,d), keep any three using physical candidate lanes
(a,b), (b,c), (c,d). If input position r is deleted, lane p chooses position
p + 1[p >= r]. Thus each lane still needs at most a two-input selector, and
the sparse weight count remains three per four. Candidate sets overlap.
The same identity realizes (M-1):M sparsity with M-1 two-input lanes.

This is established N:M sparsity expressed as CC-compatible routing; it is
NOT claimed as a new sparse format or a newly discovered multiplexer bound.
A focused search already found a prior N:M supplement explicitly comparing
3:1 multiplexers for 2:4 with 5:1 for 4:8:
[OpenReview supplement](https://openreview.net/attachment?id=vRWZsBLKqA&name=supplementary_material).
Full identification and primary inspection remain required before any novelty
claim. Ordinary 3:4 and permutation baselines are mandatory.

Candidate contribution, if useful: broadening the support of partitioned CC
while holding maximum input fan-in fixed, with an actual costed mapping and
one-shot quality evaluation. Neither this sentence nor a small positive
reconstruction result establishes publishable novelty.

## Groups and controls

For each layer, use the old RIA pair partition and its 75%-retained selection:
one active pair plus two former singletons becomes a four-input block, ordered
[pair[0], singleton[0], singleton[1], pair[1]]. Pair and singleton order is
the existing deterministic group order. Every old support is representable.
This guarantees feasible-set inclusion, not improvement by a heuristic solve.

Use the same six FC2 probes, seed-0 calibration and first eight old-development
C4 documents as the row-exception screen. Per-projection retained counts are
2304 for OPT-125M and 3072 for OPT-350M (75%, not a whole-model budget).

Four fixed alternatives:

1. Original disjoint-pair CC, OBS initialization plus two LS fits.
2. Nested four-input chains, OBS initialization plus one LS fit.
3. Nested four-input chains, OBS initialization plus two LS fits.
4. Fixed contiguous four-input blocks, the identical two-fit solver.

All second fits propose exchanges using the frozen damped quadratic proxy,
refit jointly and accept only rows whose full damped objective improves.
The generalized swap/LS routine is an adaptation, not a novel optimization
principle. FP32 solve, FP16 stored weights, eta=0.01, no gradients/retraining.
Evaluate full-moment local NMSE and a separate packed-execution identity check.

## Gate and cost disclosures

Promote the nested two-fit candidate to a separately frozen whole-model pilot
only if its geometric-mean old-development NMSE is at most 0.90 times the
original two-fit CC in BOTH models, with no individual probe above 1.05.
Report contiguous 3:4 results even if stronger than the nested candidate.
No post-hoc removal of early/late layers or change to this threshold.

At 3:4, one four-input block uses three mux lanes versus one mux plus two
singleton lanes in partitioned CC. The same maximum fan-in is NOT the same
selector count, input-port demand, metadata or area. Prefix deletion metadata
needs two bits per row/block versus one original CC bit, excluding flags/maps.
Four unique inputs feed six lane endpoints; reuse requires real fanout/wiring.
Count logical selector instances, metadata and duplicate lane endpoints. No
physical net saving, whole-chip speed or actual GPU speedup is inferred.

All previous confirmation data stay closed to fitting and selection. If the
local gate passes, whole-model PPL, strong graph controls, circuit comparison
and an independent confirmation launch are still necessary.
