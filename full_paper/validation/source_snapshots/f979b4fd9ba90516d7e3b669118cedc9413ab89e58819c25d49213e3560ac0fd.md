# Fixed-budget collision-code extension

Adaptive development extension designed after observing the first full-code
layer results. Those observations motivated a cheaper setting. This is not
confirmation, and it never changes either previous screen's promotion gate.

## Algorithm and cost contract

Within every eight-input macro, choose four disjoint pairs and EXACTLY TWO
pairs allowed to use sum/difference codes. The other two use ordinary input
selection. The richer mode is shared across output rows; each row chooses its
code independently. There are four stored coefficients / conceptual MACs,
two 4-input muxes and two 2-input muxes, 12 candidate endpoints, six direct
selector bits per row, and four pre-add/subtract operations per input token.

Ordinary two 2:4 groups have four 3-input muxes, 12 endpoints and eight direct
selector bits, with no pre-adds. Both need eight two-input mux equivalents in
a simple decomposition. These logical counts DO NOT establish equal area or
latency; pre-add arithmetic, precision, wire placement, modes and maps remain
extra costs. Any claim of net saving needs a measured common physical flow.

Compute isolated constraint costs for every pair and code using the dense
damped inverse Hessian. For each of 105 pairings, choose the two richer pairs
giving the largest decrease in summed calibration cost. The JOINT method
selects the minimum of these 630 feasible pairing/mode plans, followed by one
global constrained LS fit. This optimizes the declared proxy exactly inside
each macro, not actual global PPL.

Two SAME-FORMAT controls receive the same solve and resource budget:

- `pair_first`: optimize pairings assuming all four pairs have rich codes,
  then retain only the best two rich modes under the actual budget.
- `fixed`: fixed adjacent pairs, then choose their two best rich modes.

Use the same six layers, moments, historical development documents and rounded
forward implementation as the prior code screen. Report all methods. Reuse
prior axis-only and optimized 2:4 controls without refitting.

## Decisions before new budgeted measurements

1. Quality screen: JOINT must reduce rounded-forward development NMSE by at
   least 20% geometrically on EACH model versus the stronger of the two prior
   pruning controls per layer; no layer may worsen more than 5%.
2. Algorithm-effect screen: JOINT must improve at least 5% geometrically on
   EACH model versus the stronger SAME-FORMAT control per layer. If this fails,
   do not attribute the dictionary's gains to a novel allocation algorithm.
3. A separate whole-model pilot can still assess the full four-code candidate
   if its earlier gate passes, but must label it an existing-component candidate
   with unverified novelty and unmeasured hardware cost.

All three mode choices are frozen before their real-layer measurements.
No gradient updates, recovery training, A100 rental, or use of confirmation data.
