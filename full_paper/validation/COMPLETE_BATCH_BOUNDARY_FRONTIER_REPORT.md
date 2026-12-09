# Symmetric batch/structural development frontier

All fifteen lower CC endpoints, including failures, are retained. Eligibility requires all three seeds and both dense +10% limits. Selection is over the declared discrete grid only.

| Model | Retention | Seed | WT PPL | C4 PPL | Both pass |
|---|---:|---:|---:|---:|---|
| opt-125m | 0.775 | 0 | 32.91651 | 25.63809 | False |
| opt-125m | 0.775 | 1 | 32.72954 | 25.70778 | False |
| opt-125m | 0.775 | 2 | 32.91868 | 25.65556 | False |
| opt-125m | 0.8 | 0 | 31.82037 | 25.25187 | False |
| opt-125m | 0.8 | 1 | 31.64337 | 25.35571 | True |
| opt-125m | 0.8 | 2 | 31.87294 | 25.27408 | False |
| opt-350m | 0.8 | 0 | 26.14282 | 22.15985 | False |
| opt-350m | 0.8 | 1 | 26.05186 | 22.17204 | False |
| opt-350m | 0.8 | 2 | 26.64401 | 22.20806 | False |
| opt-350m | 0.825 | 0 | 25.49314 | 21.86970 | False |
| opt-350m | 0.825 | 1 | 25.34037 | 21.84410 | False |
| opt-350m | 0.825 | 2 | 25.73698 | 21.86584 | False |
| opt-350m | 0.85 | 0 | 24.79351 | 21.38627 | True |
| opt-350m | 0.85 | 1 | 24.70895 | 21.37956 | True |
| opt-350m | 0.85 | 2 | 25.11840 | 21.39047 | False |

| Model | Workload | Words/clock | Selected CC | Best direct | Actual cost ratio range |
|---|---|---:|---|---|---:|
| opt125 | prefill 128 | 64 | obs_parallel|0.82 | heads_ffn|0.85 | 1.085974--1.088791 |
| opt125 | prefill 128 | 128 | obs_parallel|0.82 | heads_ffn|0.85 | 1.032753--1.035437 |
| opt125 | prefill 128 | 256 | obs_parallel|0.82 | heads_ffn|0.85 | 1.008008--1.010628 |
| opt125 | prefill 2048 | 64 | obs_parallel|0.82 | heads_ffn|0.85 | 1.171322--1.205555 |
| opt125 | prefill 2048 | 128 | obs_parallel|0.82 | heads_ffn|0.85 | 1.152594--1.190358 |
| opt125 | prefill 2048 | 256 | obs_parallel|0.82 | heads_ffn|0.85 | 1.058009--1.092586 |
| opt125 | decode 128 | 64 | obs_parallel|0.82 | heads_ffn|0.85 | 1.008361--1.009827 |
| opt125 | decode 128 | 128 | obs_parallel|0.82 | heads_ffn|0.85 | 1.008361--1.009827 |
| opt125 | decode 128 | 256 | obs_parallel|0.82 | heads_ffn|0.85 | 1.008361--1.009827 |
| opt125 | decode 2048 | 64 | obs_parallel|0.82 | heads_ffn|0.85 | 1.037170--1.055248 |
| opt125 | decode 2048 | 128 | obs_parallel|0.82 | heads_ffn|0.85 | 1.037170--1.055248 |
| opt125 | decode 2048 | 256 | obs_parallel|0.82 | heads_ffn|0.85 | 1.037170--1.055248 |
| opt350 | prefill 128 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.115330--1.120697 |
| opt350 | prefill 128 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.058830--1.063313 |
| opt350 | prefill 128 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032066--1.036296 |
| opt350 | prefill 2048 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.179839--1.238772 |
| opt350 | prefill 2048 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.164724--1.232554 |
| opt350 | prefill 2048 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.081390--1.144445 |
| opt350 | decode 128 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 |
| opt350 | decode 128 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 |
| opt350 | decode 128 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 |
| opt350 | decode 2048 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 |
| opt350 | decode 2048 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 |
| opt350 | decode 2048 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 |

These are development observations. The 8-by-4 physical macro / 128-by-128 logical schedule remains a cross-scale sensitivity, not measured whole-chip acceleration.

[Raw audit](results/complete_batch_boundary_frontier.json) | [Declared extension](BATCH_LOWER_BOUNDARY_EXTENSION.md)
