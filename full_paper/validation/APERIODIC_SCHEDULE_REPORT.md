# Nonuniform input issue: a useful but limited improvement

The same feasible issue scheduler is applied to CC, structural pruning and the
dense fallback. At OPT-350M's existing +10% development-quality frontier, it
turns the 128-token, 128-input-word/cycle prefill comparison from a negative
2.269% allowance into a positive 1.513% allowance for extra area times clock
period. This is a logical cycle margin, not measured net acceleration.

The scheduler does not change weights, supports, grouping, or accumulation
order. A one-bit-per-cycle issue calendar and its serialized preload are charged.
It chooses the original periodic schedule whenever that schedule is cheaper.
The physical calendar/address controller, SRAM banking, output buffering and
global routing remain unmeasured. No optimality or broad scheduling novelty is
claimed; stream interleaving and filling pipeline gaps are established ideas.

## Workload results

Both methods use their maximum cost over the three previously evaluated
compression seeds, with a dense fallback. This is conservative cost selection,
not independent quality confirmation or a confidence interval. The graph
frontier is rho=0.935 and CC is rho=0.90. Both output projection and vocabulary
projection run only for the final prompt token. QK/AV products are counted;
the assumed unfused prefill attention performs full-square products.

| Workload | Length | Input words/cycle | Periodic allowance | Nonuniform allowance |
|---|---:|---:|---:|---:|
| prefill | 128 | 64 | -2.704% | -2.152% |
| prefill | 128 | 128 | -2.269% | 1.513% |
| prefill | 128 | 256 | 3.330% | 3.330% |
| prefill | 2048 | 64 | -4.328% | -4.321% |
| prefill | 2048 | 128 | -3.953% | -3.377% |
| prefill | 2048 | 256 | 2.270% | 2.270% |
| decode | 128 | 64 | 3.194% | 3.194% |
| decode | 128 | 128 | 3.194% | 3.194% |
| decode | 128 | 256 | 3.194% | 3.194% |
| decode | 2048 | 64 | 2.267% | 2.267% |
| decode | 2048 | 128 | 2.267% | 2.267% |
| decode | 2048 | 256 | 2.267% | 2.267% |

At OPT-125M's fixed 75% CC development point, B=128 and 128 tokens, issue
scheduling lowers CC cycles to 3,289,110, but the structural baseline still
requires fewer cycles (3,246,276). At 2048 tokens the corresponding values are
17,822,016 and 15,468,996. The existing input-volume lower bound is not violated.
These fixed 125M layouts have not both passed the matched-quality gate.

## Validation and interpretation

The source/hash audit covers 12 actual-weight numerical checks, 48 first-model
cost cases, 72 exact second-model support hashes, 63 second-model linear cost
cases, and 12 generation workloads. All original periodic costs and input
volumes are reproduced before comparison. No new PPL evaluations were made.
Separate nonuniform RTL/mapped-netlist checks are tracked in their own records;
their status is not inferred from the logical schedule tests.

The result shows that periodic issue can overestimate the penalty of mixed
input arities, especially for short prompts. It does not remove the input-volume
penalty or establish a CC accelerator win. Any physical premium above the
tabulated allowance erases the corresponding cycle advantage.

- [Raw first-model experiment](results/aperiodic_schedule.json)
- [Raw second-model experiment](results/aperiodic_second_model.json)
- [Audited summary](results/aperiodic_schedule_summary.json)
- [Cost-boundary figure](figures/aperiodic_schedule/cost_boundary.png)
- [Input-service lower bound](INPUT_SERVICE_BOUND.md)
- [Nonuniform RTL protocol](../hardware/APERIODIC_RTL_PROTOCOL.md)
