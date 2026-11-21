# Candidate graphs for one-shot Transformer column combining

This is a concrete next-method hypothesis, not an established novelty claim.
It remains contingent on the bounded whole-model screen and stronger prior-art
controls. Keep all new documents and experimental records in English.

## Intended distinction

Previous implementations partition inputs into disjoint pairs and singletons.
Instead, treat physical packed columns as edges between candidate inputs.
An input can feed more than one packed column, and an output row chooses one
endpoint per edge. The compiler must ensure distinct selected input coordinates
within that row, or explicitly account for redundant repeated contributions.
Weights are compensated once offline from calibration statistics, without
gradient recovery. Maximum candidate fan-in remains two.

The new problem to investigate is the joint choice of this graph, its physical
placement and the pruned/compensated weights under a measured cost budget.
Generic N:M sparsity, permutations, matching, LS and selector bounds already
exist. A new acronym or a special case of N:M does not create a contribution.

## A simple feasible family

Take a tree component on q input vertices and q-1 physical edges. For any one
input r to be omitted, root the tree at r and select each edge's child endpoint.
Every input except r is selected exactly once. Thus every one-deletion support
is executable with two candidates per physical column. The current chain is
the path-tree special case; changing the tree shape alone preserves this
support family and primarily changes fanout, wires and decoding.

This is an elementary constructive identity, not a claimed new theorem.
For q=4 it is exactly three-of-four retained sparsity. The next method would
need to learn useful component membership, component sizes and placement,
rather than merely renaming this special case. Forced singletons may coexist
with these components to realize a target total column count.

The moderate-budget setting is the natural first target. With n inputs and g
retained columns, one-deletion components count n-g, so their mean size is
n/(n-g) when all vertices are in such components. At 75% retention this is
four, and at 87.5% it is eight. At 50% retention the mean is two; this family
then loses its basic source of flexibility unless some inputs are removed
globally or other components are introduced. Do not promise an aggressive
50%-budget solution from this construction.

## Objective and preparation

For a graph G and calibrated input second moment H, optimize an explicitly
declared anchored reconstruction objective over executable supports and fitted
weights. A cheap first proposal can use inverse-diagonal OBS losses to attach
former singleton inputs where they reduce collision loss most. Full LS must
evaluate interactions across components. Accepting lower calibration error
does not guarantee lower PPL.

The hardware budget must include:

- Packed MAC columns and actual tile rounding.
- Unique source words and repeated input-lane endpoints; any fanout reuse must
  have a real implementation rather than free multicast assumed by an equation.
- Deletion/selection metadata, column maps and decode logic.
- Connected circuit area/timing and any changed serial service schedule.
- The unchanged vocabulary projection and the same system scope as controls.

Use established optimization components when appropriate. The paper would
need to show why optimizing the candidate graph yields a benefit that existing
N:M permutation and heterogeneous-pruning methods do not already deliver.

## Ordered decision gates

1. **Same-format control first.** Compare the current nested chain with RIA or
   Pool--Yu-style optimization for three-of-four under the identical solver,
   calibration data and input contract. Include random/fixed permutations.
   If the chain gain is explained by ordinary N:M plus permutation, retain it
   as a control and do not claim a novel method from the current construction.
2. **Compiler and circuit feasibility.** Implement a four-input/three-lane
   front end with reference arithmetic, explicit fanout and metadata. Compare
   against the strongest existing direct/CC implementations under the same
   flow. Low maximum fan-in is insufficient if input service or layout grows.
3. **Graph optimization only with a surviving budget.** Optimize component
   membership/size with a predeclared cost function, holding row-wise retained
   weight count fixed for ablations. Compare cost-aware and cost-blind versions.
4. **Whole-model quality-matched execution cost.** Use the existing strong
   coupled head/FFN family at the same PPL tolerance, including its producer
   savings. Extend beyond mild FC2-only compression before claiming a useful
   hardware reduction. Report all operating points and failures.
5. **New confirmation.** Freeze one recipe and all comparators, then use fresh
   calibration pipelines and reserved evaluation documents not used in any
   existing search. Add downstream tasks and a different Transformer family.

The existing 6 GB GPU supports the next local probes and small-model quality
runs. No rental is needed to answer the first two gates. Larger-model runs
should follow a surviving software/hardware mechanism, with a separate bounded
resource estimate before any paid rental. No GPU rental is currently launched.
