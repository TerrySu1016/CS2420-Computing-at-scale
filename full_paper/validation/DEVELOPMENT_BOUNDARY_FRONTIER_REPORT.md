# Development frontier after completing the lower structural grid

The additional 350M budgets reuse the original candidate scores exactly. All three seeds and both dense +10% limits are required. The original alternatives and fixed batch-OBS interpretation remain in this audit. These are development observations, not independent confirmation.

| Retention | Seed | WT PPL | C4 PPL | Both pass |
|---|---:|---:|---:|---|
| 0.8 | 0 | 27.76385 | 22.29974 | False |
| 0.8 | 1 | 27.75548 | 22.80397 | False |
| 0.8 | 2 | 28.34665 | 22.44231 | False |
| 0.825 | 0 | 26.65554 | 21.74632 | False |
| 0.825 | 1 | 26.37452 | 21.99695 | False |
| 0.825 | 2 | 26.91499 | 21.82049 | False |
| 0.85 | 0 | 25.22954 | 21.12896 | False |
| 0.85 | 1 | 25.27652 | 21.33016 | False |
| 0.85 | 2 | 25.46979 | 21.16532 | False |
| 0.875 | 0 | 24.24802 | 20.69183 | True |
| 0.875 | 1 | 24.39004 | 20.84351 | True |
| 0.875 | 2 | 24.64510 | 20.73346 | True |

| Model | Workload | Input words/clock | Best direct family | Primary CC cost-ratio range |
|---|---|---:|---|---|
| opt125 | prefill 128 | 64 | heads_ffn|0.85 | 1.085974 to 1.088791 |
| opt125 | prefill 128 | 128 | heads_ffn|0.85 | 1.032753 to 1.035437 |
| opt125 | prefill 128 | 256 | heads_ffn|0.85 | 1.008008 to 1.010628 |
| opt125 | prefill 2048 | 64 | heads_ffn|0.85 | 1.171322 to 1.205555 |
| opt125 | prefill 2048 | 128 | heads_ffn|0.85 | 1.152594 to 1.190358 |
| opt125 | prefill 2048 | 256 | heads_ffn|0.85 | 1.058009 to 1.092586 |
| opt125 | decode 128 | 64 | heads_ffn|0.85 | 1.008361 to 1.009827 |
| opt125 | decode 128 | 128 | heads_ffn|0.85 | 1.008361 to 1.009827 |
| opt125 | decode 128 | 256 | heads_ffn|0.85 | 1.008361 to 1.009827 |
| opt125 | decode 2048 | 64 | heads_ffn|0.85 | 1.037170 to 1.055248 |
| opt125 | decode 2048 | 128 | heads_ffn|0.85 | 1.037170 to 1.055248 |
| opt125 | decode 2048 | 256 | heads_ffn|0.85 | 1.037170 to 1.055248 |
| opt350 | prefill 128 | 64 | heads_ffn|0.875 | 1.115330 to 1.120697 |
| opt350 | prefill 128 | 128 | heads_ffn|0.875 | 1.058830 to 1.063313 |
| opt350 | prefill 128 | 256 | heads_ffn|0.875 | 1.032066 to 1.036296 |
| opt350 | prefill 2048 | 64 | heads_ffn|0.875 | 1.179839 to 1.238772 |
| opt350 | prefill 2048 | 128 | heads_ffn|0.875 | 1.164724 to 1.232554 |
| opt350 | prefill 2048 | 256 | heads_ffn|0.875 | 1.081390 to 1.144445 |
| opt350 | decode 128 | 64 | heads_ffn|0.875 | 1.032384 to 1.035706 |
| opt350 | decode 128 | 128 | heads_ffn|0.875 | 1.032384 to 1.035706 |
| opt350 | decode 128 | 256 | heads_ffn|0.875 | 1.032384 to 1.035706 |
| opt350 | decode 2048 | 64 | heads_ffn|0.875 | 1.066453 to 1.108332 |
| opt350 | decode 2048 | 128 | heads_ffn|0.875 | 1.066453 to 1.108332 |
| opt350 | decode 2048 | 256 | heads_ffn|0.875 | 1.066453 to 1.108332 |

Minimum means minimum among the tested methods, budgets and implementations, not a global optimum. Area-times-cycles remains an 8-by-4 physical macro joined to a 128-by-128 logical schedule; memory and full-array physical costs are unmeasured.

[Full audit](results/development_boundary_frontier.json) | [Declared extension](OPT350_HEAD_BOUNDARY_EXTENSION.md)
