# Equal-data teacher recovery: complete development comparison

Four trajectories and eight endpoints completed. All support, frozen-parameter, data-prefix, source, endpoint-hash and update-count checks passed. Intermediate and final ledger entries describe the same endpoints, not independent replications.

| Method | Tokens | WT PPL | C4 PPL | Training seconds incl. teacher |
|---|---:|---:|---:|---:|
| CC + CE (no dropout) | 1,048,576 | 33.55778 | 25.35651 | 181.2 |
| CC + teacher KL | 1,048,576 | 32.55729 | 25.29716 | 335.8 |
| Graph fine + teacher KL | 1,048,576 | 34.06517 | 26.71538 | 377.9 |
| Graph KL allocation + teacher KL | 1,048,576 | 33.21219 | 26.75061 | 194.1 |
| CC + CE (no dropout) | 4,194,304 | 34.10585 | 25.42898 | 1245.8 |
| CC + teacher KL | 4,194,304 | 32.14610 | 25.20595 | 1415.3 |
| Graph fine + teacher KL | 4,194,304 | 33.11072 | 26.14645 | 1354.6 |
| Graph KL allocation + teacher KL | 4,194,304 | 32.41078 | 26.15832 | 814.9 |

## Frozen development gate

- 256 updates: dense ratios {'validation': 1.130350292814905, 'c4_development': 1.0871339498097776}; geometric-mean PPL ratio versus the stronger graph 0.962818; gate **False**.
- 1024 updates: dense ratios {'validation': 1.1160743771585324, 'c4_development': 1.083214256413356}; geometric-mean PPL ratio versus the stronger graph 0.977611; gate **False**.

## Scope

This is gradient recovery with a dense teacher. It is not no-retraining
compression. Distillation, LS/OBS and the existing group/allocator components
are prior art. Comparison with the older dropout-enabled CE run changes both
the objective and dropout; the no-dropout CE arm is the clean objective
control. A better CE arm requires equally trained graph CE controls before
promotion. Both graph labels describe their allocation strategy; both new
graph trajectories train with the same teacher KL objective.

The paired C4 bootstrap intervals are descriptive development intervals,
conditional on these pipelines. They do not establish independent seed
replication. The reserved confirmation remains sealed. Coupled head/FFN
removal and SliceGPT with equal recovery, a second model, downstream behavior
and the actual hardware service boundary remain separate gates. Consequently,
a development pass here alone is not a paper main-result pass.

Training times are observed elapsed times on the local laptop, including
teacher forward passes but excluding endpoint evaluations. CPU circuit tools
also ran during this campaign, so these times are resource diagnostics, not
a controlled benchmark of the runtime overhead of different objectives.

- [Frozen protocol](TEACHER_RECOVERY_PROTOCOL.md)
- [Launch](teacher_recovery_launch.json)
- [Raw results](results/teacher_recovery.jsonl)
- [Audited summary](results/teacher_recovery_summary.json)
- [Curves](figures/teacher_recovery/teacher_curve.png)
