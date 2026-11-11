# Unique-data recovery: completed comparison

Three complete trajectories and nine fixed endpoints were audited. All methods
use the same unique data prefix, batch size, optimizer schedule and update
count. This is development evidence; the reserved confirmation remains sealed.

| Method | Input tokens | WT PPL | C4 development PPL | Training seconds |
|---|---:|---:|---:|---:|
| CC, cheap OBS + LS | 1,048,576 | 33.26707 | 25.35966 | 133.7 |
| Graph, fine sensitivity | 1,048,576 | 35.13208 | 26.97906 | 149.3 |
| Graph, KL sensitivity | 1,048,576 | 34.36027 | 27.01797 | 145.1 |
| CC, cheap OBS + LS | 4,194,304 | 33.62452 | 25.32697 | 576.1 |
| Graph, fine sensitivity | 4,194,304 | 34.47477 | 26.51739 | 571.5 |
| Graph, KL sensitivity | 4,194,304 | 33.83130 | 26.54583 | 539.1 |
| CC, cheap OBS + LS | 10,485,760 | 33.85593 | 25.46553 | 1407.3 |
| Graph, fine sensitivity | 10,485,760 | 33.92482 | 26.29126 | 1440.6 |
| Graph, KL sensitivity | 10,485,760 | 33.32868 | 26.30843 | 1610.8 |

## Frozen gate

- 256 updates: dense ratios {'validation': 1.1549932345861176, 'c4_development': 1.0898200633666513}; CC / stronger graph geometric-mean PPL ratio 0.953289; development gate **False**.
- 1024 updates: dense ratios {'validation': 1.1674033875560175, 'c4_development': 1.0884149483577172}; CC / stronger graph geometric-mean PPL ratio 0.973783; development gate **False**.
- 2560 updates: dense ratios {'validation': 1.1754377278523218, 'c4_development': 1.094369683065452}; CC / stronger graph geometric-mean PPL ratio 0.991602; development gate **False**.

## Interpretation

The old 4M repeated-data experiment and this unique-data experiment have
different exposure schedules. The new trajectories extend the original 1M
prefix with fresh unique documents; they do not repeat documents. Nevertheless,
more unique data need not improve the fixed recovery recipe. This experiment
does not isolate the cause: optimizer settings, dropout, 512-token training
contexts, domain distribution and parameters outside decoder linear weights all remain
possible contributors. Do not infer that all recovery training is ineffective.

The two graph controls receive LS compensation and their own sensitivity
allocations at 6,366 static-linear tiles. CC uses 6,246 tiles; multiplying by
the previous 1.02105924 macro premium approximately matches that static cost.
The [new schedule study](ARRAY_SCHEDULE_REPORT.md) shows that this proxy is
insufficient for a latency or whole-array efficiency claim. These comparisons
establish quality under the stated static budget, not measured acceleration.

All nine endpoint files, frozen source/assets, token counts, masks and frozen
parameters passed audit. Per-window NLL reproduces each PPL. The C4 intervals
in the numerical summary are descriptive paired document bootstrap intervals
(20,000 draws, seed 242116), conditioned on these development pipelines. They
are not confirmatory significance tests and do not cover new random seeds.

The microbatch-4 implementation differs from older microbatch-1 historical
runs, so all controls were rerun here. A CPU test and actual-model resource
probe verify that intermediate FP16 deployment evaluation restores FP32
training weights and RNG. An initial preflight bookkeeping error (missing
detach before a tensor hash) is preserved; it occurred after resource-test
updates, before any quality evaluation, and was fixed before the study launch.

- [Frozen protocol](DIVERSE_RECOVERY_PROTOCOL.md)
- [Data and exclusions](diverse_recovery_data.json)
- [Launch and exact control records](diverse_recovery_launch.json)
- [Raw endpoint ledger](results/diverse_recovery.jsonl)
- [Audited numerical summary](results/diverse_recovery_summary.json)
- [Quality curves](figures/diverse_recovery/unique_data_curve.png)
- [Separately declared teacher-recovery follow-up](TEACHER_RECOVERY_PROTOCOL.md)
