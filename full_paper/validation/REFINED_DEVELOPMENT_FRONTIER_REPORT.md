# Refined final development frontier

The four additional 125M structural budgets close a coarse sampling gap. Every earlier endpoint, both lower-budget extensions, ten physical implementations and both service sensitivities remain represented. Independent confirmation is still unopened.

| Retention | Seed | WT PPL | C4 PPL | Both pass |
|---:|---:|---:|---:|---|
| 0.825 | 0 | 31.17360 | 24.99804 | True |
| 0.825 | 1 | 31.32728 | 25.23394 | True |
| 0.825 | 2 | 31.64749 | 25.10091 | True |
| 0.83 | 0 | 30.80329 | 24.87666 | True |
| 0.83 | 1 | 31.05377 | 25.08740 | True |
| 0.83 | 2 | 31.52707 | 25.00183 | True |
| 0.835 | 0 | 30.44293 | 24.76715 | True |
| 0.835 | 1 | 30.76725 | 24.99193 | True |
| 0.835 | 2 | 31.35706 | 24.90134 | True |
| 0.84 | 0 | 30.39506 | 24.67406 | True |
| 0.84 | 1 | 30.58574 | 24.88326 | True |
| 0.84 | 2 | 31.19012 | 24.79044 | True |

| Model | Workload | Words/clock | CC | Strong direct | Actual ratio range | Free-selector oracle range |
|---|---|---:|---|---|---:|---:|
| opt125 | prefill 128 | 64 | obs_parallel|0.82 | heads_ffn|0.825 | 1.112295--1.115481 | 1.004175--1.007082 |
| opt125 | prefill 128 | 128 | obs_parallel|0.82 | heads_ffn|0.825 | 1.056704--1.059514 | 1.003211--1.005884 |
| opt125 | prefill 128 | 256 | obs_parallel|0.82 | heads_ffn|0.825 | 1.031386--1.034141 | 1.003211--1.005884 |
| opt125 | prefill 2048 | 64 | obs_parallel|0.82 | heads_ffn|0.825 | 1.210059--1.246737 | 1.060213--1.092326 |
| opt125 | prefill 2048 | 128 | obs_parallel|0.82 | heads_ffn|0.825 | 1.190100--1.230400 | 1.066351--1.102374 |
| opt125 | prefill 2048 | 256 | obs_parallel|0.82 | heads_ffn|0.825 | 1.092436--1.129341 | 1.066351--1.102374 |
| opt125 | decode 128 | 64 | obs_parallel|0.82 | heads_ffn|0.825 | 1.028712--1.030253 | 0.999439--1.000927 |
| opt125 | decode 128 | 128 | obs_parallel|0.82 | heads_ffn|0.825 | 1.028712--1.030253 | 0.999439--1.000927 |
| opt125 | decode 128 | 256 | obs_parallel|0.82 | heads_ffn|0.825 | 1.028712--1.030253 | 0.999439--1.000927 |
| opt125 | decode 2048 | 64 | obs_parallel|0.82 | heads_ffn|0.825 | 1.061121--1.080063 | 1.032459--1.050883 |
| opt125 | decode 2048 | 128 | obs_parallel|0.82 | heads_ffn|0.825 | 1.061121--1.080063 | 1.032459--1.050883 |
| opt125 | decode 2048 | 256 | obs_parallel|0.82 | heads_ffn|0.825 | 1.061121--1.080063 | 1.032459--1.050883 |
| opt350 | prefill 128 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.115330--1.120697 | 1.004370--1.008389 |
| opt350 | prefill 128 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.058830--1.063313 | 1.004363--1.008468 |
| opt350 | prefill 128 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032066--1.036296 | 1.004363--1.008468 |
| opt350 | prefill 2048 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.179839--1.238772 | 1.047956--1.099968 |
| opt350 | prefill 2048 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.164724--1.232554 | 1.055674--1.117228 |
| opt350 | prefill 2048 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.081390--1.144445 | 1.055674--1.117228 |
| opt350 | decode 128 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 | 1.003191--1.006403 |
| opt350 | decode 128 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 | 1.003191--1.006403 |
| opt350 | decode 128 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.032384--1.035706 | 1.003191--1.006403 |
| opt350 | decode 2048 | 64 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 | 1.037775--1.078516 |
| opt350 | decode 2048 | 128 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 | 1.037775--1.078516 |
| opt350 | decode 2048 | 256 | obs_parallel|0.875 | heads_ffn|0.875 | 1.066453--1.108332 | 1.037775--1.078516 |

The oracle is an intentionally optimistic synthetic execution sensitivity. All cost conclusions retain the small-macro / logical-array and single-corner limitations.

[Actual frontier](results/refined_development_frontier.json) | [Complete service audit](results/refined_service_sensitivities.json)
