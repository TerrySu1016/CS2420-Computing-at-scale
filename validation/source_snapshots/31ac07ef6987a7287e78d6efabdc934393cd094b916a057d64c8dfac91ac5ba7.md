# Bounded alternate direction: preserve attention, redistribute FFN packing

## Motivation and scope

The current `obs_parallel` parent at 75% decoder work packs FC2 and attention
Q/K/output projections, while FC1 stays dense. The trajectory study holds this
allocation fixed. Before extrapolating its failure to column combining, test
whether spending the same tile budget in both FFN projections is less harmful.
This is a distinct allocation intervention, not a further LS hyperparameter
extension. It makes no claim that FFN sparsity or layer allocation is new.

Use exactly two alternate allocations on OPT-125M seed 0, frozen before either
new PPL is observed. Each of the 12 blocks uses identical input-column counts:

| Recipe | FC1 columns (original 768) | FC2 columns (original 3072) | Attention |
|---|---:|---:|---|
| `ffn_balanced` | 512 | 1792 | All dense |
| `ffn_input_heavy` | 384 | 2304 | All dense |

Each block has 144 attention tiles and 180 FFN tiles, hence 3888 decoder tiles
and 6246 including the unchanged vocabulary matrix. The comparison to the
historical `obs_parallel` parent is at exactly equal tile work and retained
weight slots. Every packed group has one or two candidates. Column counts are
multiples of 128; no benefit from unexecuted padding is counted.

Keep the best existing OBS-initialized parallel-exchange selection, both LS
fits, damping, cached 128-sequence moments and RIA pair partitions unchanged.
Keep all biases unchanged and use no gradient training. Packing FC1 changes
the post-activation inputs to FC2, while its LS uses dense moments; this is an
explicit limitation of this cheap screen. No compensation extension is silently
combined with it. No producer compaction, input basis transform, or new operator
is introduced. The selector/map storage is recomputed for each allocation.

## Decision

Evaluate the full existing WT validation and C4 development sets. Promote only
if both PPLs improve and their geometric mean is at least 2% below the historical
parent. Select the best mean log-PPL; ties favor shorter construction time.
Promotion still requires a second calibration seed, a strong channel baseline
at the same area-screen budget, OPT-350M transfer and new disjoint confirmation.
The +10% dense quality gate is unchanged. Failure stops these two uniform
FFN-only recipes; it does not exclude all nonuniform or jointly fitted schemes.

Timing starts from the same cached moments/groups as the parent, and includes
the full build. Report failures and both candidates. Do not rent a GPU for this
screen. It can execute serially on the existing 6 GB GPU after trajectory jobs.
