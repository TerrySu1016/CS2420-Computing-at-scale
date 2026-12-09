# Perfect-service development sensitivity

All original CC weights and packed tile counts are fixed. Selection, row-dependent gather and selector metadata are free; CC receives the best direct macro area. This is an optimistic synthetic cost, not achieved hardware.

| Model / recipe | Workload | Words/clock | Quality eligible | Best direct | Oracle/direct range |
|---|---|---:|---|---|---:|
| opt-125m / obs_parallel|0.82 | prefill 128 | 64 | True | heads_ffn|0.85 | 0.980413--0.983183 |
| opt-125m / obs_parallel|0.82 | prefill 128 | 128 | True | heads_ffn|0.85 | 0.980472--0.983025 |
| opt-125m / obs_parallel|0.82 | prefill 128 | 256 | True | heads_ffn|0.85 | 0.980472--0.983025 |
| opt-125m / obs_parallel|0.82 | prefill 2048 | 64 | True | heads_ffn|0.85 | 1.026273--1.056334 |
| opt-125m / obs_parallel|0.82 | prefill 2048 | 128 | True | heads_ffn|0.85 | 1.032746--1.066498 |
| opt-125m / obs_parallel|0.82 | prefill 2048 | 256 | True | heads_ffn|0.85 | 1.032746--1.066498 |
| opt-125m / obs_parallel|0.82 | decode 128 | 64 | True | heads_ffn|0.85 | 0.979668--0.981098 |
| opt-125m / obs_parallel|0.82 | decode 128 | 128 | True | heads_ffn|0.85 | 0.979668--0.981098 |
| opt-125m / obs_parallel|0.82 | decode 128 | 256 | True | heads_ffn|0.85 | 0.979668--0.981098 |
| opt-125m / obs_parallel|0.82 | decode 2048 | 64 | True | heads_ffn|0.85 | 1.009155--1.026750 |
| opt-125m / obs_parallel|0.82 | decode 2048 | 128 | True | heads_ffn|0.85 | 1.009155--1.026750 |
| opt-125m / obs_parallel|0.82 | decode 2048 | 256 | True | heads_ffn|0.85 | 1.009155--1.026750 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 128 | 64 | True | heads_ffn|0.875 | 1.004370--1.008389 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 128 | 128 | True | heads_ffn|0.875 | 1.004363--1.008468 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 128 | 256 | True | heads_ffn|0.875 | 1.004363--1.008468 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 2048 | 64 | True | heads_ffn|0.875 | 1.047956--1.099968 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 2048 | 128 | True | heads_ffn|0.875 | 1.055674--1.117228 |
| opt-350m / diagonal_obs_ls|0.875 | prefill 2048 | 256 | True | heads_ffn|0.875 | 1.055674--1.117228 |
| opt-350m / diagonal_obs_ls|0.875 | decode 128 | 64 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / diagonal_obs_ls|0.875 | decode 128 | 128 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / diagonal_obs_ls|0.875 | decode 128 | 256 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / diagonal_obs_ls|0.875 | decode 2048 | 64 | True | heads_ffn|0.875 | 1.037775--1.078516 |
| opt-350m / diagonal_obs_ls|0.875 | decode 2048 | 128 | True | heads_ffn|0.875 | 1.037775--1.078516 |
| opt-350m / diagonal_obs_ls|0.875 | decode 2048 | 256 | True | heads_ffn|0.875 | 1.037775--1.078516 |
| opt-350m / obs_parallel|0.875 | prefill 128 | 64 | True | heads_ffn|0.875 | 1.004370--1.008389 |
| opt-350m / obs_parallel|0.875 | prefill 128 | 128 | True | heads_ffn|0.875 | 1.004363--1.008468 |
| opt-350m / obs_parallel|0.875 | prefill 128 | 256 | True | heads_ffn|0.875 | 1.004363--1.008468 |
| opt-350m / obs_parallel|0.875 | prefill 2048 | 64 | True | heads_ffn|0.875 | 1.047956--1.099968 |
| opt-350m / obs_parallel|0.875 | prefill 2048 | 128 | True | heads_ffn|0.875 | 1.055674--1.117228 |
| opt-350m / obs_parallel|0.875 | prefill 2048 | 256 | True | heads_ffn|0.875 | 1.055674--1.117228 |
| opt-350m / obs_parallel|0.875 | decode 128 | 64 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / obs_parallel|0.875 | decode 128 | 128 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / obs_parallel|0.875 | decode 128 | 256 | True | heads_ffn|0.875 | 1.003191--1.006403 |
| opt-350m / obs_parallel|0.875 | decode 2048 | 64 | True | heads_ffn|0.875 | 1.037775--1.078516 |
| opt-350m / obs_parallel|0.875 | decode 2048 | 128 | True | heads_ffn|0.875 | 1.037775--1.078516 |
| opt-350m / obs_parallel|0.875 | decode 2048 | 256 | True | heads_ffn|0.875 | 1.037775--1.078516 |

Ratios above one favor the strong structural control. The scope is the fixed arithmetic/tiling/preload contract, not all architectures or possible CC quality endpoints.

[Raw record](results/perfect_service_development.json) | [Protocol](PERFECT_SERVICE_ORACLE_PROTOCOL.md)
