# Follow-up specified-format storage screen

This exploratory accounting was added after the first 350M compaction result. It does not change the primary quality/work criterion or select new configurations. It reuses the [fully stated FP16 format](./LINEAR_STORAGE_REPORT.md): packed values, input permutations, one group-length flag and compact/fixed row selectors, plus the tied vocabulary matrix and any embedding projections. Headers are equal-size for all methods.

Compacted FC1 row counts may be nonmultiples of 128. Storage uses their exact sizes; tile work rounds up. Compacted group lengths and selector counts are checked from the actual remapped groups. Biases, normalization/position data, alignment and working memory remain excluded. This is not a checkpoint encoder, memory-traffic measurement or latency model.

| Model | PPL gate | Method | Budget | Compact format MiB, min–max seeds | Fixed selectors MiB, min–max seeds |
|---|---:|---|---:|---:|---:|
| opt125 | +5% | graph | 89.0% | 217.6415–217.6415 | 217.6415–217.6415 |
| opt125 | +10% | graph | 85.0% | 211.2665–211.2665 | 211.2665–211.2665 |
| opt125 | +5% | cc_compact | 100.0% | 235.6415–235.6415 | 235.6415–235.6415 |
| opt125 | +10% | cc_compact | 85.0% | 209.2639–209.2649 | 212.1247–212.1961 |
| opt125 | +5% | hybrid_compact | 87.5% | 214.7785–214.7811 | 217.6918–217.8300 |
| opt125 | +10% | hybrid_compact | 85.0% | 210.9160–210.9206 | 213.7351–213.8078 |
| opt350 | +5% | graph | 100.0% | 627.0955–627.0955 | 627.0955–627.0955 |
| opt350 | +10% | graph | 93.5% | 589.5955–589.5955 | 589.5955–589.5955 |
| opt350 | +5% | cc_compact | 100.0% | 627.0955–627.0955 | 627.0955–627.0955 |
| opt350 | +10% | cc_compact | 90.0% | 572.8609–572.8630 | 577.6114–577.6134 |

Frontiers are exactly the all-seed, both-dataset choices in [the main follow-up report](./COMPACTION_FOLLOWUP_REPORT.md). A smaller value here does not by itself pass the area/throughput screen, and separate ideal savings must not be multiplied to invent speedup.

[Machine-readable accounting](./results/followup_storage_summary.json)
