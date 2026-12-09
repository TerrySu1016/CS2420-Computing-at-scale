# Historical quality frontiers under the new circuit measurements

This table changes only the circuit cost assigned to previously measured three-seed quality frontiers. It adds no new model-quality evidence. Earlier reports remain historical snapshots.
Every calibration seed must pass both development datasets at the stated threshold. The strongest previously measured mild channel controls are included. These are finite-grid frontiers, not continuous optima.
Both 32-receiver implementations use the same strongest valid direct-input area as denominator. A dense fallback provisions direct hardware.

| Model | Method | PPL gate | Circuit | Candidate / graph budget | Full tiles, candidate / graph | Area ratio | Modeled cost reduction |
|---|---|---:|---|---|---|---:|---:|
| opt125 | cc_compact | +5% | original | 100.0% / 89.0% | 7542 / 6966 | 1.000000 | -8.27% |
| opt125 | cc_compact | +5% | predecoded | 100.0% / 89.0% | 7542 / 6966 | 1.000000 | -8.27% |
| opt125 | cc_compact | +10% | original | 85.0% / 85.0% | 6666 / 6762 | 1.024599 | -1.01% |
| opt125 | cc_compact | +10% | predecoded | 85.0% / 85.0% | 6666 / 6762 | 1.021059 | -0.66% |
| opt125 | hybrid_compact | +5% | original | 87.5% / 89.0% | 6852 / 6966 | 1.024599 | -0.78% |
| opt125 | hybrid_compact | +5% | predecoded | 87.5% / 89.0% | 6852 / 6966 | 1.021059 | -0.43% |
| opt125 | hybrid_compact | +10% | original | 85.0% / 85.0% | 6720 / 6762 | 1.024599 | -1.82% |
| opt125 | hybrid_compact | +10% | predecoded | 85.0% / 85.0% | 6720 / 6762 | 1.021059 | -1.47% |
| opt350 | cc_compact | +5% | original | 100.0% / 100.0% | 20068 / 20068 | 1.000000 | 0.00% |
| opt350 | cc_compact | +5% | predecoded | 100.0% / 100.0% | 20068 / 20068 | 1.000000 | 0.00% |
| opt350 | cc_compact | +10% | original | 90.0% / 93.5% | 18212 / 18868 | 1.024599 | 1.10% |
| opt350 | cc_compact | +10% | predecoded | 90.0% / 93.5% | 18212 / 18868 | 1.021059 | 1.44% |

Positive cost reduction is conditional on the global area-times-static-linear-work model. It does not establish measured acceleration, identical PPL, or independent quality confirmation.
The machine-readable table also reports the maximum tolerable area ratio and a break-even bound for additional unchanged work. A negative bound already fails with zero omitted work.
[Original quality evidence](COMPACTION_FOLLOWUP_REPORT.md) | [New circuit measurements](PREDECODE_CONTROL_REPORT.md) | [Cost interpretation](DIRECTIONS_COST_INTERPRETATION.md) | [Raw transfer calculation](results/historical_cost_transfer.json)
