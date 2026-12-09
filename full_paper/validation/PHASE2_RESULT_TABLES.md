# Phase 2 result tables

Dense OPT-125M: validation PPL 28.802830, test PPL 27.655869.

## Prespecified operator-family screen

| Only compressed family | Validation PPL | Increase | Ideal block tile ratio | Mean calibration local NMSE |
|---|---:|---:|---:|---:|
| fc1 | 40.390707 | 40.23% | 1.2000 | 0.015529 |
| fc2 | 31.824785 | 10.49% | 1.2000 | 0.070328 |
| self_attn.q_proj | 31.035337 | 7.75% | 1.0435 | 0.027523 |
| self_attn.k_proj | 31.510730 | 9.40% | 1.0435 | 0.020844 |
| self_attn.v_proj | 33.203143 | 15.28% | 1.0435 | 0.095549 |
| self_attn.out_proj | 31.571149 | 9.61% | 1.0435 | 0.088868 |

## Common 4,320-tile development budget

| Configuration | Validation PPL | Increase | Compression seconds |
|---|---:|---:|---:|
| uniform_fixed_matched_tiles | 36.665106 | 27.30% | 131.6 |
| diagnostic_fc2 | 31.824785 | 10.49% | 47.3 |
| fc2_swap | 32.004157 | 11.11% | 60.9 |
| fc2_cov | 32.178178 | 11.72% | 67.7 |
| fc2_ria | 31.542676 | 9.51% | 304.0 |
| fc2_ria_mean | 33.581893 | 16.59% | 29.4 |
| fc2_ria_affine | 31.540726 | 9.51% | 48.2 |
| Physically sliced FFN75 + shared LS | 33.749072 | 17.17% | 27.3 |

## Frozen recipe confirmation

| Seed | CC validation PPL | Channel validation PPL | CC test PPL | Channel test PPL | CC test increase |
|---:|---:|---:|---:|---:|---:|
| 0 | 31.542676 | 33.749072 | 30.190242 | 32.164353 | 9.16% |
| 1 | 31.741845 | 33.490979 | 30.577989 | 32.246752 | 10.57% |
| 2 | 32.710526 | 35.272370 | 31.169877 | 33.441887 | 12.71% |

## Fixed-support mechanism controls

Validation PPL without compensation on the exact seed-0 RIA mask: **34.275608**.

| Recovery rule | Pooled held-out local squared-error reduction vs masking |
|---|---:|
| fc2_ria | 31.95% |
| fc2_ria_affine | 31.97% |
| fc2_ria_mean | 3.43% |

The pooled metric weights layers by masked squared error. It uses the same fresh dense trajectories and disjoint C4 documents. It is not an accumulated-model error measure.

## Role-matched vision controls

| Model | Dense top-1 | FC2 masking | Same mask + LS | LS recovery (pp, conditional 95% CI) | Total parameter fraction removed |
|---|---:|---:|---:|---:|---:|
| convnext_base.fb_in1k | 73.9000% | 70.1625% | 72.1875% | 2.0250 [1.5500, 2.4875] | 23.64% |
| deit_base_patch16_224.fb_in1k | 70.9250% | 67.3625% | 69.0625% | 1.7000 [1.2000, 2.2250] | 16.35% |

Intervals use 2,000 paired resamples within the fixed 1,000 classes, conditional on one calibration split and checkpoint pair. The models lose different fractions of total parameters.
