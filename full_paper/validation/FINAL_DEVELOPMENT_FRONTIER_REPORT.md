# Complete development quality/circuit frontier

Both platforms choose their own certified, timing-closed implementation and one quality-eligible family/budget by worst-seed cost. All alternatives are retained. The new batch-OBS recipe remains the primary transfer interpretation; a separate descriptive frontier includes older and diagonal-OBS candidates on 350M.

| Model | Workload | Input words/clock | Best direct family | Primary CC cost-ratio range | All three favorable |
|---|---|---:|---|---|---|
| opt125 | prefill 128 | 64 | heads_ffn|0.85 | 1.085974 to 1.088791 | False |
| opt125 | prefill 128 | 128 | heads_ffn|0.85 | 1.032753 to 1.035437 | False |
| opt125 | prefill 128 | 256 | heads_ffn|0.85 | 1.008008 to 1.010628 | False |
| opt125 | prefill 2048 | 64 | heads_ffn|0.85 | 1.171322 to 1.205555 | False |
| opt125 | prefill 2048 | 128 | heads_ffn|0.85 | 1.152594 to 1.190358 | False |
| opt125 | prefill 2048 | 256 | heads_ffn|0.85 | 1.058009 to 1.092586 | False |
| opt125 | decode 128 | 64 | heads_ffn|0.85 | 1.008361 to 1.009827 | False |
| opt125 | decode 128 | 128 | heads_ffn|0.85 | 1.008361 to 1.009827 | False |
| opt125 | decode 128 | 256 | heads_ffn|0.85 | 1.008361 to 1.009827 | False |
| opt125 | decode 2048 | 64 | heads_ffn|0.85 | 1.037170 to 1.055248 | False |
| opt125 | decode 2048 | 128 | heads_ffn|0.85 | 1.037170 to 1.055248 | False |
| opt125 | decode 2048 | 256 | heads_ffn|0.85 | 1.037170 to 1.055248 | False |
| opt350 | prefill 128 | 64 | heads_ffn|0.9 | 1.086485 to 1.090901 | False |
| opt350 | prefill 128 | 128 | heads_ffn|0.9 | 1.031778 to 1.035350 | False |
| opt350 | prefill 128 | 256 | heads_ffn|0.9 | 1.005697 to 1.009043 | False |
| opt350 | prefill 2048 | 64 | heads_ffn|0.9 | 1.148437 to 1.194265 | False |
| opt350 | prefill 2048 | 128 | heads_ffn|0.9 | 1.134120 to 1.186696 | False |
| opt350 | prefill 2048 | 256 | heads_ffn|0.9 | 1.052976 to 1.101865 | False |
| opt350 | decode 128 | 64 | heads_ffn|0.9 | 1.007023 to 1.009636 | False |
| opt350 | decode 128 | 128 | heads_ffn|0.9 | 1.007023 to 1.009636 | False |
| opt350 | decode 128 | 256 | heads_ffn|0.9 | 1.007023 to 1.009636 | False |
| opt350 | decode 2048 | 64 | heads_ffn|0.9 | 1.040655 to 1.073352 | False |
| opt350 | decode 2048 | 128 | heads_ffn|0.9 | 1.040655 to 1.073352 | False |
| opt350 | decode 2048 | 256 | heads_ffn|0.9 | 1.040655 to 1.073352 | False |

These are development results with the old seeds. The 8-by-4 physical macro joined to 128-by-128 scheduling is a scaling sensitivity, not a routed full array or measured whole-chip latency/energy. Exact connectivity is ideal zero-delay behavior; timing remains a separate typical-corner/global-route result. SRAM/banking, global control/wiring, output buffering and nonlinear work are not measured here.

The common-unmodeled-cycle allowances in the [full audit](results/final_development_frontier.json) show one sensitivity to omitted serial work; they are not a bound on all omitted implementation costs. Support-based producer cleanup on 125M is not used to inherit unchanged-shape PPL without an explicit deployment check. Recovery comparisons are a separate matched-training study. No independent confirmation or paper main-result gate has passed through this analysis alone.
