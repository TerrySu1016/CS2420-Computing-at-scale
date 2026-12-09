# FFN producer footprint and an unimplemented compaction opportunity

This calculation uses the complete six-point alpha mask audit and the matched-work seed-0 graph controls. It does not modify a model, its executed tile counts or its quality frontier. Counts sum values across twelve FFNs for one token; they are **not peak memory, measured traffic or energy**.

| Alpha | Budget | CC produced hidden values | CC input dimensions selected | Channel produced hidden values | CC / channel production |
|---:|---:|---:|---:|---:|---:|
| 2 | 87.5% | 36864 | 34544 | 29952 | 1.2308 |
| 4 | 87.5% | 36864 | 34808 | 29952 | 1.2308 |
| 8 | 87.5% | 36864 | 34954 | 29952 | 1.2308 |
| 2 | 75.0% | 36864 | 34544 | 23040 | 1.6000 |
| 4 | 75.0% | 36864 | 34802 | 23040 | 1.6000 |
| 8 | 75.0% | 36864 | 34890 | 23040 | 1.6000 |

At 87.5%, the current CC pipeline produces 23.08% more intermediate FFN values than the graph pipeline at the same block work. For alpha 2, its FC2 masks select 34,544 input dimensions across layers versus the graph pipeline's 29,952 retained hidden dimensions. These aggregate counts do not establish memory latency; scheduling and reuse determine transfers.

## Dead producers: an explicit limit of the executed implementation

A hidden feature never selected by any row of FC2 has an all-zero FC2 column. Removing its matching FC1 row and bias, then reindexing the FC2 selector metadata, preserves the FFN function in exact arithmetic. This is ordinary dead-feature elimination, not a proposed novel method. The current CC implementation keeps the original FC1 dimensions.

For each layer with u selected hidden dimensions, physical row compaction could change FC1 work from 24 × 6 tiles to ceil(u / 128) × 6 tiles. The following is an **unimplemented analytical opportunity**, not a re-evaluated or confirmed quality/cost point. It does not change the published measured frontiers or establish bitwise CUDA equivalence.

| Alpha | Budget | Executed block tiles | Potential FC1 tiles removed | Hypothetical block tiles |
|---:|---:|---:|---:|---:|
| 2 | 87.5% | 4536 | 96 | 4440 |
| 4 | 87.5% | 4536 | 84 | 4452 |
| 8 | 87.5% | 4536 | 72 | 4464 |
| 2 | 75.0% | 3888 | 96 | 3792 |
| 4 | 75.0% | 3888 | 84 | 3804 |
| 8 | 75.0% | 3888 | 72 | 3816 |

Any future compaction experiment must physically build the new graph, reindex groups and input layout, check finite-precision quality, and recompute the all-seed same-quality frontiers. It is not legitimate to subtract these seed-0 estimates from every budget or from fresh-confirmed costs. The existing null payoff result applies to the stated executed pipeline, not every possible column-combining compiler.

[Verified source masks](./INPUT_DELIVERY_REPORT.md) | [Machine-readable accounting](./results/input_footprint_summary.json)
