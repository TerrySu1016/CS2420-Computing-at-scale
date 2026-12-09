# Stronger axis-only control

Stronger axis-selection control, 75% retention, same pair groups/subset, calibration, allocation and joint LS; 3 seeds on 125M/350M and seed 0 on 1.3B.

| Model | Method | Seeds | WT PPL | C4 PPL | Both gates |
|---|---|---:|---:|---:|---:|
| OPT-125m | cc | 3 | 35.7004 | 27.0035 | 0/3 |
| OPT-125m | cc_axis | 3 | 34.4945 | 26.3691 | 0/3 |
| OPT-125m | lc | 3 | 29.3810 | 23.8125 | 3/3 |
| OPT-350m | cc | 3 | 30.1905 | 23.9689 | 0/3 |
| OPT-350m | cc_axis | 3 | 28.5536 | 23.3138 | 0/3 |
| OPT-350m | lc | 3 | 23.5696 | 20.2247 | 3/3 |
| OPT-1.3b | cc | 1 | 17.0052 | 15.8315 | 0/1 |
| OPT-1.3b | cc_axis | 1 | 16.5171 | 15.5055 | 1/1 |
| OPT-1.3b | lc | 1 | 15.2492 | 14.3620 | 1/1 |

[Per-seed paired intervals and source records](axis_control_summary.json). All data are development evidence; this ablation was declared before observing its scores.
