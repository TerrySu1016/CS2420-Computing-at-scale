# Automatically derived validation tables

All language-model development values use WikiText-2 validation; G1 uses its test split. Seed 0 except the declared light-budget seed check; no language-model confidence intervals.

## G1: official test-set reproduction

| Method | PPL (FP32 CE) | Paper anchor | Relative difference | Compression s | Peak allocated MiB |
|---|---:|---:|---:|---:|---:|
| dense | 27.6559 | 27.66 | -0.015% | 0.0 | 1235 |
| wanda | 39.0026 | 38.96 | +0.109% | 27.8 | 1628 |
| sparsegpt-original | 36.9019 | 36.85 | +0.141% | 110.3 | 1622 |
| magnitude | 193.3843 | 193.00 | +0.199% | 0.1 | 1236 |

## G2: same-split development comparisons

| Method | Compensation | Seed | Retained block entries / slots | PPL | Compression s | Peak allocated MiB |
|---|---|---:|---:|---:|---:|---:|
| dense | none | 0 | 1.000 | 28.8028 | 0.0 | 1235 |
| fixed | none | 0 | 0.500 | 193.2987 | 44.0 | 1878 |
| fixed | obs | 0 | 0.500 | 133.9188 | 99.7 | 1878 |
| swap | obs | 0 | 0.500 | 117.6469 | 167.6 | 1878 |
| channel | exact_ls | 0 | 0.500 | 810.5145 | 32.3 | 1878 |
| ria_wanda | obs | 0 | 0.500 | 107.5342 | 561.1 | 1878 |
| ria_score | obs | 0 | 0.500 | 119.3002 | 527.1 | 1878 |
| fixed | exact_ls | 0 | 0.500 | 91.1192 | 77.5 | 1878 |
| swap | exact_ls | 0 | 0.500 | 80.8619 | 119.7 | 1878 |
| swap | obs | 0 | 0.875 | 31.6576 | 144.8 | 1878 |
| fixed | obs | 0 | 0.875 | 34.3630 | 84.7 | 1878 |
| channel | exact_ls | 0 | 0.875 | 41.6075 | 33.1 | 1878 |
| ria_wanda | exact_ls | 0 | 0.500 | 77.9642 | 467.1 | 1878 |
| swap | obs | 1 | 0.875 | 31.9196 | 82.9 | 1878 |
| swap | obs | 2 | 0.875 | 31.2162 | 80.9 | 1878 |
| wanda (unstructured) | native | 0 | 0.500 | 40.8632 | 25.4 | 1628 |
| sparsegpt-original (unstructured) | native | 0 | 0.500 | 38.3663 | 96.1 | 1622 |
| wanda (unstructured) | native | 0 | 0.875 | 28.6816 | 24.7 | 1628 |
| sparsegpt-original (unstructured) | native | 0 | 0.866 | 29.1083 | 91.6 | 1622 |

SliceGPT: residual width 768 → 384; PPL **361.7838**; total parameter ratio **0.8476** (106,158,304/125,239,296); compression 131.4 s; peak allocated 1194 MiB.
Its residual-width reduction is not the same cost constraint as the grouped slot ratio.

SliceGPT: residual width 768 → 768; PPL **28.8054**; total parameter ratio **1.4214** (178,015,840/125,239,296); compression 103.8 s; peak allocated 1331 MiB.
Its residual-width reduction is not the same cost constraint as the grouped slot ratio.

SliceGPT: residual width 768 → 672; PPL **35.4574**; total parameter ratio **1.2729** (159,415,552/125,239,296); compression 104.7 s; peak allocated 1294 MiB.
Its residual-width reduction is not the same cost constraint as the grouped slot ratio.

## Exploratory vision results

| Model | Method | Accuracy % | Drop vs own dense, pp | Conditional 95% interval, pp | Peak MiB |
|---|---|---:|---:|---|---:|
| convnext_base.fb_in1k | dense | 73.900 | 0.000 | [0.000, 0.000] | 523 |
| convnext_base.fb_in1k | magnitude_row50 | 71.438 | 2.462 | [1.925, 2.987] | 488 |
| convnext_base.fb_in1k | wanda_row50 | 71.513 | 2.388 | [1.912, 2.888] | 488 |
| convnext_base.fb_in1k | cc_fixed_1of2 | 60.662 | 13.237 | [12.425, 14.037] | 488 |
| deit_base_patch16_224.fb_in1k | dense | 70.925 | 0.000 | [0.000, 0.000] | 426 |
| deit_base_patch16_224.fb_in1k | magnitude_row50 | 64.062 | 6.863 | [6.137, 7.612] | 399 |
| deit_base_patch16_224.fb_in1k | wanda_row50 | 66.300 | 4.625 | [3.988, 5.300] | 399 |
| deit_base_patch16_224.fb_in1k | cc_fixed_1of2 | 47.600 | 23.325 | [22.337, 24.288] | 398 |

Pruning scope, convnext_base.fb_in1k: 72 eligible modules, 94.541% of 88,591,464 total parameters. Each pruned method removes half of those eligible weights.

Pruning scope, deit_base_patch16_224.fb_in1k: 48 eligible modules, 98.114% of 86,567,656 total parameters. Each pruned method removes half of those eligible weights.

DeiT drop minus ConvNeXt drop, magnitude_row50: +4.400 pp [+3.537, +5.275]. Positive means DeiT loses more accuracy in this paired comparison.

DeiT drop minus ConvNeXt drop, wanda_row50: +2.237 pp [+1.487, +3.012]. Positive means DeiT loses more accuracy in this paired comparison.

DeiT drop minus ConvNeXt drop, cc_fixed_1of2: +10.088 pp [+8.974, +11.213]. Positive means DeiT loses more accuracy in this paired comparison.

Intervals resample evaluation images within each of the 1,000 fixed classes, preserving pairing. They condition on this calibration split and these two checkpoints; they do not measure architecture causality or calibration-seed uncertainty.
