# Prespecified component checks at 87.5% block work

Development only, OPT-125M seed 0, same 4,536-tile budget and existing WT/C4 evaluation documents. Nine configurations include two exact 128-sequence references and seven new evaluations:

| Comparison | Configurations |
|---|---|
| Grouping | Fixed consecutive pairs, the existing bounded random-swap baseline, RIA pairs; all use 128 sequences and LS |
| Compensation | RIA with and without LS; identical groups, supports and allocation |
| Full calibration amount | 32, 64, 128 sequences, separately for RIA CC and graph pruning |

For grouping, freeze the original 128-sequence sensitivity allocation. Fixed pairs are consecutive original columns. The existing swap routine starts from those full pairs, uses squared Wanda scores, seed 0 and 4N proposals, then the same partial-pair selection reaches the exact per-operator column counts. This is a deliberately bounded prior-style baseline, not an equal-runtime comparison or a claim of a new grouping algorithm.

For calibration amount, use prefixes of the original 128-sequence calibration sample. Recompute all dense moments, the required RIA partitions, and both methods' half-width sensitivities using that prefix; the same four teacher-KL sequences are available in every condition. Recompute each method's allocation. Thus the entire compression pipeline uses only the stated amount, rather than fitting LS on fewer examples while secretly using the larger dataset to select the mask. Preserve the original held-out document exclusions.

Use the original primal LS implementation, model precision and numerical settings. No gradient retraining. All choices precede these ablation outcomes. Report all points and paired C4 document intervals; one seed is insufficient for a population-level robustness claim. Hardware alpha remains 2, so these checks change model quality, metadata or preprocessing cost, not the provisioned selector design.
