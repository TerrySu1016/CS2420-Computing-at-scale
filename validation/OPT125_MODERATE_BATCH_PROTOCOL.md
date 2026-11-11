# Fixed moderate-budget transfer of batch-OBS on OPT-125M

Declared before new moderate-budget batch-OBS evaluations. The prior 125M
cheap-selection finalist was tested at the aggressive 0.75 allocation; its
subsequent recovery studies have not established the fixed +10% quality gate.
The original 125M frontier already contains RIA/Wanda + LS at 0.82. Its three
development-seed WT scores are 31.92343, 31.92660 and 32.43910, all above the
31.68311 limit. The worst pipeline needs about a 2.33% WT improvement. This
motivates this particular budget; it was chosen adaptively from development
history and is not an independent confirmation choice.

Run the same previously selected `obs_parallel` routine as the new 350M
extension at **0.82 retention**, old seeds **0/1/2**, with no gradients.
Freeze the existing allocations, pair partitions, singleton/pair split rule,
moments and 1% damping. This budget contains both FC2 and some attention
projections; preserve the exact original per-matrix mask hashes before
changing survivors. Use inverse-diagonal initialization, a simultaneous
exchange proposal, exact refit and rowwise rollback. There is no new algorithm
claim and no extra search over supports, layers or budgets in this extension.

Require all three seeds to satisfy both original +10% development PPL limits.
Record every result, endpoint, source/data hash and solver/selection diagnostic.
The old 0.85 structural frontier is a feasible comparator; its quality cannot
be assigned to a smaller budget. Actual input, selector, vocabulary, attention
and array costs must be recounted before describing any benefit. A positive
case still requires a stronger eligible head/FFN control and independently
frozen confirmation; a failure closes this single transfer point.

Queue after the complete 350M batch-transfer family. The reserved construction
seeds and confirmation documents remain unopened. All resource use stays local.
