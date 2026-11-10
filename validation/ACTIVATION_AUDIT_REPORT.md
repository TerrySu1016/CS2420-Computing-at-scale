# Exploratory activation audit on development documents

Pristine dense models, 64 existing C4 development windows, 131,072 observed token positions per layer. These two forward-pass collections are not compression evaluations or fresh confirmation. Zero means exactly zero at every observed FP16 activation. Results cannot establish inactivity on all future inputs or isolate model-size/architecture effects.

| Model | Block (0-based) | Held-out-zero features | Calibration-zero features active on held-out, seeds 0 / 1 / 2 |
|---|---:|---:|---|
| opt125 | 0 | 0 | 0 / 0 / 0 |
| opt125 | 1 | 290 | 2 / 2 / 3 |
| opt125 | 2 | 515 | 0 / 1 / 1 |
| opt125 | 3 | 1250 | 0 / 0 / 0 |
| opt125 | 4 | 237 | 0 / 0 / 0 |
| opt125 | 5 | 30 | 0 / 0 / 0 |
| opt125 | 6 | 3 | 0 / 0 / 0 |
| opt125 | 7 | 1 | 0 / 0 / 0 |
| opt125 | 8 | 0 | 0 / 0 / 0 |
| opt125 | 9 | 0 | 0 / 0 / 0 |
| opt125 | 10 | 0 | 0 / 0 / 0 |
| opt125 | 11 | 0 | 0 / 0 / 0 |
| opt350 | 0 | 1 | 0 / 0 / 0 |
| opt350 | 1 | 0 | 0 / 0 / 0 |
| opt350 | 2 | 0 | 0 / 0 / 0 |
| opt350 | 3 | 0 | 0 / 0 / 0 |
| opt350 | 4 | 0 | 0 / 0 / 0 |
| opt350 | 5 | 0 | 0 / 0 / 0 |
| opt350 | 6 | 0 | 0 / 0 / 0 |
| opt350 | 7 | 0 | 0 / 0 / 0 |
| opt350 | 8 | 0 | 0 / 0 / 0 |
| opt350 | 9 | 0 | 0 / 0 / 0 |
| opt350 | 10 | 0 | 0 / 0 / 0 |
| opt350 | 11 | 0 | 0 / 0 / 0 |
| opt350 | 12 | 0 | 0 / 0 / 0 |
| opt350 | 13 | 0 | 0 / 0 / 0 |
| opt350 | 14 | 0 | 0 / 0 / 0 |
| opt350 | 15 | 0 | 0 / 0 / 0 |
| opt350 | 16 | 0 | 0 / 0 / 0 |
| opt350 | 17 | 0 | 0 / 0 / 0 |
| opt350 | 18 | 0 | 0 / 0 / 0 |
| opt350 | 19 | 0 | 0 / 0 / 0 |
| opt350 | 20 | 0 | 0 / 0 / 0 |
| opt350 | 21 | 0 | 0 / 0 / 0 |
| opt350 | 22 | 0 | 0 / 0 / 0 |
| opt350 | 23 | 0 | 0 / 0 / 0 |

This is an observational explanation to investigate, not a causal ablation of hybrid allocation. A feature that is inactive on calibration can activate on held-out data; the table retains such exceptions. The compiler pass has a different guarantee: once the packed FC2 weight column is identically zero, its producer can be removed for any input.

[Protocol](./ACTIVATION_AUDIT_PROTOCOL.md) · [Raw audit](./results/activation_audit.jsonl) · [Calibration profile](./CALIBRATION_ZERO_PROFILE.md)
