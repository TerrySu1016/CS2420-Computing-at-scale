# Secondary zero-shot task evaluation

Full zero-shot tasks, seed 0, 75% block retention; secondary development evidence. Descriptive paired item bootstrap, 5000 resamples, no multiple-testing correction or equivalence claim.

Completed endpoints: 8/8.

| Model | Format | PIQA accuracy (%) | ARC-Easy normalized accuracy (%) |
|---|---|---:|---:|
| OPT-125m | CC | 62.350 | 38.552 |
| OPT-125m | DENSE | 62.894 | 39.941 |
| OPT-125m | LC c=1 | 62.296 | 39.857 |
| OPT-125m | LC | 62.786 | 39.394 |
| OPT-350m | CC | 62.840 | 38.047 |
| OPT-350m | DENSE | 64.527 | 40.362 |
| OPT-350m | LC c=1 | 64.527 | 40.362 |
| OPT-350m | LC | 64.200 | 40.109 |

## Paired differences

| Model | Method | Reference | Task | Difference (pp) | 95% interval (pp) |
|---|---|---|---|---:|---|
| OPT-125m | CC | DENSE | piqa | -0.544 | [-1.741, +0.653] |
| OPT-125m | CC | DENSE | arc_easy | -1.389 | [-2.525, -0.295] |
| OPT-125m | LC c=1 | DENSE | piqa | -0.598 | [-1.360, +0.109] |
| OPT-125m | LC c=1 | DENSE | arc_easy | -0.084 | [-0.884, +0.673] |
| OPT-125m | LC c=1 | CC | piqa | -0.054 | [-1.197, +1.088] |
| OPT-125m | LC c=1 | CC | arc_easy | +1.305 | [+0.210, +2.399] |
| OPT-125m | LC | DENSE | piqa | -0.109 | [-0.925, +0.707] |
| OPT-125m | LC | DENSE | arc_easy | -0.547 | [-1.389, +0.295] |
| OPT-125m | LC | CC | piqa | +0.435 | [-0.707, +1.578] |
| OPT-125m | LC | CC | arc_easy | +0.842 | [-0.253, +1.978] |
| OPT-350m | CC | DENSE | piqa | -1.687 | [-3.047, -0.326] |
| OPT-350m | CC | DENSE | arc_easy | -2.315 | [-3.577, -1.010] |
| OPT-350m | LC c=1 | DENSE | piqa | +0.000 | [-0.816, +0.816] |
| OPT-350m | LC c=1 | DENSE | arc_easy | +0.000 | [-0.926, +0.926] |
| OPT-350m | LC c=1 | CC | piqa | +1.687 | [+0.381, +2.992] |
| OPT-350m | LC c=1 | CC | arc_easy | +2.315 | [+1.052, +3.577] |
| OPT-350m | LC | DENSE | piqa | -0.326 | [-1.197, +0.544] |
| OPT-350m | LC | DENSE | arc_easy | -0.253 | [-1.178, +0.673] |
| OPT-350m | LC | CC | piqa | +1.360 | [+0.000, +2.720] |
| OPT-350m | LC | CC | arc_easy | +2.062 | [+0.800, +3.325] |

A confidence interval containing zero does not establish equivalence. All completed results are retained, including regressions. Raw scores and item identities accompany every endpoint.
