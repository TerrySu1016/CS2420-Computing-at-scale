# Equal recovery with stronger hardware-budget graph baselines

All methods use the same one-pass training data and 256-update schedule. Both stronger graph baselines receive 6,366 static-linear tiles, compared with 6,246 for CC/hybrid. Charging the latter global area ratio gives a packing cost cap of 6377.5360. Graph uses the largest affordable tile increment; the residual cap difference is under 0.2%.
Two allocation algorithms are included: the existing 128-channel fine-grid quadratic sensitivity allocation, and actual isolated-layer full-model KL scores with D's candidate table and exact allocator. Neither uses fresh confirmation data.
The stronger development control by minimum worst-dataset ratio to dense is **kl**. Both remain in the report.

| Method | WT after | C4 after | Area-adjusted full static-linear work | Retained trainable block weights |
|---|---:|---:|---:|---:|
| fine graph, area budget | 35.19775 | 27.01128 | 6366.0000 | 65,667,072 |
| kl graph, area budget | 34.32235 | 27.03018 | 6366.0000 | 65,667,072 |
| graph, equal tiles | 36.70631 | 27.92066 | 6246.0000 | 63,700,992 |
| cc, equal tiles | 33.96640 | 25.83571 | 6377.5360 | 63,700,992 |
| hybrid, equal tiles | 33.18022 | 25.78675 | 6377.5360 | 63,700,992 |

| Candidate / area-budget graph | WT ratio | C4 ratio | Paired C4 95% CI, development |
|---|---:|---:|---|
| cc / fine | 0.96502 | 0.95648 | [0.94448, 0.96746] |
| hybrid / fine | 0.94268 | 0.95467 | [0.94544, 0.96341] |
| cc / kl | 0.98963 | 0.95581 | [0.94547, 0.96556] |
| hybrid / kl | 0.96672 | 0.95400 | [0.94581, 0.96186] |

Graph is coupled FFN channel pruning with compensation and its own allocation. CC/hybrid also have attention-projection packing candidates at this aggressive budget; this is a comparison of supported recipes, not an isolated same-layer mask experiment.
The recovery protocol matches data and optimizer updates, not exact training FLOPs. These are development outcomes, not evidence of future-seed robustness, a +10% quality pass, measured acceleration, or gradient-free compression.
[Fine-grid control protocol](DIRECTION_C_COST_CONTROL.md) | [Whole-model KL control protocol](DIRECTION_C_KL_CONTROL.md) | [Audited summary](results/direction_c_cost_summary.json) | [All directions](DIRECTIONS_SCREEN_REPORT.md)
