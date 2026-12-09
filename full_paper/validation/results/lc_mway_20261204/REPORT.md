# LC group-size experiments

Fixed-scale one-shot LC; development screening, no retraining. All rows use explicit FP16 prefix arithmetic.

| Model | Block retention | Seed | Maximum group | WT PPL | C4 PPL | Both +10% gates |
|---|---:|---:|---:|---:|---:|---|
| OPT-125m | 75% | 0 | 2 | 29.0902 | 23.9112 | pass |
| OPT-125m | 75% | 0 | 4 | 32.8416 | 25.8149 | fail |
| OPT-125m | 75% | 0 | 8 | 37.5299 | 28.2147 | fail |
| OPT-125m | 87.5% | 0 | 2 | 28.2059 | 23.4753 | pass |
| OPT-125m | 87.5% | 0 | 4 | 29.1325 | 24.0999 | pass |
| OPT-125m | 87.5% | 0 | 8 | 30.5068 | 24.9034 | pass |

## Paired contrasts against two-column LC

Ratios below one favor the larger group. Intervals use 5,000 paired resamples: four-window circular blocks for WikiText and documents for C4, conditional on the calibration seed. No multiple-testing correction.

| Model / retention / seed / group | WT PPL ratio [95% CI] | C4 PPL ratio [95% CI] |
|---|---:|---:|
| 125m / 75% / 0 / 4 | 1.1290 [1.1231, 1.1346] | 1.0796 [1.0738, 1.0860] |
| 125m / 75% / 0 / 8 | 1.2901 [1.2809, 1.2991] | 1.1800 [1.1674, 1.1936] |
| 125m / 87.5% / 0 / 4 | 1.0329 [1.0300, 1.0358] | 1.0266 [1.0236, 1.0298] |
| 125m / 87.5% / 0 / 8 | 1.0816 [1.0784, 1.0848] | 1.0608 [1.0551, 1.0672] |

## Analytical candidate-bank cost

These are counts for compressed operators, not synthesized areas or measured array speedups. All methods have the same allocated tiles at a given model/seed/budget. The full prefix bank includes unused-by-some-rows streams; physical pruning of globally unused streams is not implemented.

| Model / retention / seed / group | Tiles | Direction bits | Pre-adds / token | Maximum dependent pre-add stages |
|---|---:|---:|---:|---:|
| 125m / 75% / 0 / 2 | 3888 | 42,467,328 | 55,296 | 1 |
| 125m / 75% / 0 / 4 | 3888 | 28,321,536 | 128,950 | 3 |
| 125m / 75% / 0 / 8 | 3888 | 24,284,160 | 998,736 | 7 |
| 125m / 87.5% / 0 / 2 | 4536 | 21,233,664 | 27,648 | 1 |
| 125m / 87.5% / 0 / 4 | 4536 | 14,157,312 | 64,496 | 3 |
| 125m / 87.5% / 0 / 8 | 4536 | 12,137,472 | 500,692 | 7 |

## Interpretation limits

The tested dictionary contains axes and full signed sums, with a fixed scale of one. A negative outcome would rule out this specified extension under these grouping/budget settings, not every possible multi-column LC algorithm. Different group sizes use size-specific partitions and a greedy partial-group selector. The g=2 control delegates to the original implementation exactly.

GPU evaluation time is a reference-implementation cost. It must not be reported as systolic-array speedup. The earlier 48-PE g=2 physical measurements do not validate g=4 or g=8 circuitry.

## Execution state

```json
[
  {
    "file": "opt125m_lc_a2_r0.75_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.75,
      "max_group": 2,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  },
  {
    "file": "opt125m_lc_a2_r0.875_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.875,
      "max_group": 2,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  },
  {
    "file": "opt125m_lc_a4_r0.75_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.75,
      "max_group": 4,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  },
  {
    "file": "opt125m_lc_a4_r0.875_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.875,
      "max_group": 4,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  },
  {
    "file": "opt125m_lc_a8_r0.75_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.75,
      "max_group": 8,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  },
  {
    "file": "opt125m_lc_a8_r0.875_s0.json",
    "config": {
      "model": "125m",
      "seed": 0,
      "rho": 0.875,
      "max_group": 8,
      "representation": "axes_plus_full_signed_sums",
      "shared_scale": "fixed_one"
    },
    "status": "completed",
    "error": null
  }
]
```
