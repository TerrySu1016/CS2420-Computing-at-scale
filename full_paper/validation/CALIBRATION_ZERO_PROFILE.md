# Exploratory calibration inactivity profile

This descriptive audit was motivated by the different dead-producer counts after compaction. It does not change a grouping, allocation, quality threshold or pipeline. Exactly zero FC2 input second-moment diagonal means that feature was zero in the recorded pristine-dense calibration activations. It does not establish inactivity on future inputs. Both checkpoints use pointwise ReLU, but differ in normalization, width, depth and embedding projections; this is not a size-only or Transformer-versus-CNN causal comparison.

| Model | Block index (0-based) | Calibration-zero features, seeds 0 / 1 / 2 | Common to all seeds |
|---|---:|---|---:|
| opt125 | 0 | 0 / 0 / 0 | 0 |
| opt125 | 1 | 291 / 290 / 292 | 288 |
| opt125 | 2 | 514 / 514 / 515 | 513 |
| opt125 | 3 | 1247 / 1249 / 1246 | 1246 |
| opt125 | 4 | 235 / 235 / 235 | 235 |
| opt125 | 5 | 30 / 30 / 30 | 30 |
| opt125 | 6 | 3 / 3 / 3 | 3 |
| opt125 | 7 | 1 / 1 / 1 | 1 |
| opt125 | 8 | 0 / 0 / 0 | 0 |
| opt125 | 9 | 0 / 0 / 0 | 0 |
| opt125 | 10 | 0 / 0 / 0 | 0 |
| opt125 | 11 | 0 / 0 / 0 | 0 |
| opt350 | 0 | 0 / 0 / 1 | 0 |
| opt350 | 1 | 0 / 0 / 0 | 0 |
| opt350 | 2 | 0 / 0 / 0 | 0 |
| opt350 | 3 | 0 / 0 / 0 | 0 |
| opt350 | 4 | 0 / 0 / 0 | 0 |
| opt350 | 5 | 0 / 0 / 0 | 0 |
| opt350 | 6 | 0 / 0 / 0 | 0 |
| opt350 | 7 | 0 / 0 / 0 | 0 |
| opt350 | 8 | 0 / 0 / 0 | 0 |
| opt350 | 9 | 0 / 0 / 0 | 0 |
| opt350 | 10 | 0 / 0 / 0 | 0 |
| opt350 | 11 | 0 / 0 / 0 | 0 |
| opt350 | 12 | 0 / 0 / 0 | 0 |
| opt350 | 13 | 0 / 0 / 0 | 0 |
| opt350 | 14 | 0 / 0 / 0 | 0 |
| opt350 | 15 | 0 / 0 / 0 | 0 |
| opt350 | 16 | 0 / 0 / 0 | 0 |
| opt350 | 17 | 0 / 0 / 0 | 0 |
| opt350 | 18 | 0 / 0 / 0 | 0 |
| opt350 | 19 | 0 / 0 / 0 | 0 |
| opt350 | 20 | 0 / 0 / 0 | 0 |
| opt350 | 21 | 0 / 0 / 0 | 0 |
| opt350 | 22 | 0 / 0 / 0 | 0 |
| opt350 | 23 | 0 / 0 / 0 | 0 |

The mixed allocator uses measured calibration teacher-KL sensitivity, not this count. A concentration of inactive calibration features in a graph-selected block is a descriptive explanation to investigate; it is not an isolated causal ablation. After a selected FC2 mask makes an entire weight column zero, deleting its FC1 producer is algebraically valid for all inputs, independently of whether the original feature could have activated elsewhere.

[Per-feature sets and source hashes](./results/calibration_zero_profile.json) · [Main follow-up protocol](./FOLLOWUP_COMPACTION_PROTOCOL.md)
