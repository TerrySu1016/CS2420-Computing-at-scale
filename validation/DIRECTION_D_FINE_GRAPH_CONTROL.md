# Existing finer graph allocator as an additional control

Declared before any D candidate or D model-quality result. The same-candidate
pure restrictions isolate the effect of mixing, but their coarse width grid
alone is not the strongest available channel-pruning baseline.

Also run the existing graph-consistent, LS-compensated FFN method with every
128-channel width increment between 1,536 and 3,072. It uses its own previously
measured whole-model half-width KL sensitivities and the existing quadratic
allocation rule. The calibration tokens, LS, dense checkpoint and development
evaluation sets are identical. This adds a stronger alternative baseline;
it does not change D's candidate grid or optimization after seeing its results.

Use exactly the D direct-area budgets rho=0.90,0.92,0.94 of 7,542 full static
linear tiles. With 2,358 fixed output-head tiles, the fine graph block cap is
`12 * floor((rho*7542 - 2358)/12)`. Measure the physically sliced shapes and
evaluate all three points, seed 0. Do not infer performance by interpolating
the earlier coarser budget curves.

D can be promoted as the main direction only after comparison with both the
same-table pure graph restriction and this stronger existing alternative.
Keep all unfavorable comparisons. Any final fresh-document baseline must
reflect the strongest relevant development comparator, selected and frozen
before the fresh documents are evaluated.
