# Why whole-row compensation can change the preferred survivor

This note explains the implemented experiment, not an algorithmic novelty claim.

## Two isolated columns are an instructive special case

For target `y = w_a x_a + w_b x_b`, use input second moments
`H_aa = E[x_a^2]`, `H_bb = E[x_b^2]`, `H_ab = E[x_a x_b]`.
Without an intercept or regularization, the best fit retaining only `a` has
coefficient `w_a + w_b H_ab/H_aa` and squared residual

`L_a = w_b^2 H_bb (1 - r^2)`, where `r^2 = H_ab^2/(H_aa H_bb)`.

Retaining only `b` instead gives `L_b = w_a^2 H_aa (1 - r^2)`.
Therefore (away from degenerate ties) isolated two-column LS picks the same
survivor as squared Wanda energy `w_i^2 H_ii`. Correlation changes the size of
the residual but the common factor cancels when choosing which input to keep.
This special-case identity does not extend to the full multilayer pipeline,
larger groups, arbitrary regularization or a context of other retained inputs.

The new experiment includes all other retained inputs when evaluating a swap.
For example, a high-energy input may be predictable from a retained singleton,
while a smaller input provides unique information. In that case the globally
compensated row can prefer the smaller member of a pair. The independent test
fixture explicitly checks this case with a rectangular least-squares oracle.

## Exact conditional cost in the implementation

For one output row, the objective is

`min_u (u-w)^T H (u-w) + lambda ||u-w||^2`, with `u_R = 0`.

`R` is the set of deleted input positions, one per paired group. Let
`A = H + lambda I`, `C = A^-1`, `Q = (C_RR)^-1`, `z = Q w_R`.
The optimal objective is `w_R^T z`; the optimal coefficients are
`u = w - C_:R z`. These are standard constrained quadratic identities.

To exchange the deleted input at position `j` with its currently kept partner
`b`, define `s = Q C_Rb`, `d = Q_jj`, and

- `v = C_bb - C_bR Q C_Rb + s_j^2/d`;
- `e = w_b - C_bR z + s_j z_j/d`.

The exact change in the optimally compensated objective is

`Delta = e^2/v - z_j^2/d`.

All other group choices are fixed for this comparison, but all remaining
coefficients are refit. Negative Delta improves the anchored objective.
The code updates the constraint inverse through a Schur complement, then
independently refactors at pass end and uses the existing LS solver for final
FP16 weights. The test compares these costs to direct augmented rectangular
least squares, independently of the inverse identity.

## Search and novelty boundaries

The method is deliberately bounded: a cheap fixed-other-coefficients loss
ranks candidate pairs, at most 64 are visited per output row, and there is one
pass. Candidate ordering is fixed during the pass. This can miss good swaps
and does not certify even a complete one-swap local optimum.

The [pinned SparseGPT implementation](vendor/sparsegpt/sparsegpt.py) already
uses inverse-Hessian-scaled scores to choose entries within N:M groups, then
propagates compensation errors sequentially. It is not identical to the exact
conditional survivor exchanges here, but it is direct evidence that selecting
pruning positions with compensation information is established prior art.
The current experiment compares against the existing score + exact-LS CC
pipeline. It is not a superiority comparison against group-constrained
SparseGPT/OBS or a completed novelty review.

[Implementation](../ccpack/ls_selection.py) | [Independent tests](../tests/test_ls_selection.py)
| [Frozen protocol](LS_SELECTION_PROTOCOL.md)
