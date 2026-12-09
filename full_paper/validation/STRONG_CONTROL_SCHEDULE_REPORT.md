# Corrected costs for stronger structural controls and generation

The corrected run contains 162 linear cost records and 936 generation records. It reproduces all 36 previous OPT-350M workload summaries under their old convention and leaves every OPT-125M workload unchanged. Source and input hashes were rechecked. No new model-quality score was obtained.

## Correction and execution convention

The first extension applied final-block query pruning to short CC operator names but missed fully qualified graph names. Its OPT-350M final-query comparison is invalid. The preserved [erratum](STRONG_CONTROL_SCHEDULE_EXTENSION.md) and a naming-invariance test document the correction. Only [v2 raw results](results/strong_control_schedule_v2.json) support the new comparison.

For generation prefill, retain all final-block keys and values, but compute its query, attention output, output projection, FFN and SliceGPT shortcuts only for the last token. Compute the vocabulary projection and OPT-350M project-out only for that token. Apply this ordinary optimization to every method. Four functional tests verify last-token logits, the full cache and next-token decode, including pruned heads and SliceGPT. It is not a new compression method.

## OPT-125M: fixed-layout costs, not matched-quality winners

128 input words/clock, 128-by-128 logical tiles, one-hop row forwarding:

| Workload | Dense | CC | FFN fine | FFN KL allocation | Heads + FFN | SliceGPT 512 |
|---|---:|---:|---:|---:|---:|---:|
| prefill 128 | 3,607,818 | 3,056,334 | 3,014,154 | 3,008,058 | 2,985,138 | 2,955,002 |
| prefill 2048 | 22,584,498 | 22,079,358 | 19,825,074 | 19,726,818 | 17,516,898 | 19,520,162 |
| decode 128 | 2,961,642 | 2,478,636 | 2,511,234 | 2,511,234 | 2,495,934 | 2,468,338 |
| decode 2048 | 4,063,242 | 3,580,236 | 3,612,834 | 3,612,834 | 3,368,034 | 3,569,938 |

Head pruning reduces QK/AV work and KV storage as well as projection dimensions. SliceGPT includes both shortcut transforms and its restored 768-wide final output/vocabulary projection. These initializers have different quality; this table cannot identify a quality-matched winner. The equal-recovery study must supply that comparison.

## OPT-350M: allowable additional area

These are the existing development frontiers: CC at 90% nominal columns and the refined graph at 93.5%, with three previously used seeds. Each cell is the minimum allowable area premium across paired seeds, with the original dense model as a baseline fallback. It is a deterministic sensitivity range, not a confidence interval or fresh seed confirmation.

| Row broadcast K | Workload | 64 words/clock | 128 words/clock | 256 words/clock |
|---:|---|---:|---:|---:|
| 1 | prefill 128 | -2.125% | 1.531% | 3.338% |
| 1 | prefill 2048 | -5.157% | -3.486% | 2.300% |
| 1 | decode 128 | 3.194% | 3.194% | 3.194% |
| 1 | decode 2048 | 2.267% | 2.267% | 2.267% |
| 4 | prefill 128 | -3.230% | 1.070% | 3.301% |
| 4 | prefill 2048 | -5.327% | -3.713% | 2.296% |
| 4 | decode 128 | 3.094% | 3.094% | 3.094% |
| 4 | decode 2048 | 2.224% | 2.224% | 2.224% |
| 8 | prefill 128 | -3.458% | 0.971% | 3.293% |
| 8 | prefill 2048 | -5.356% | -3.752% | 2.295% |
| 8 | decode 128 | 3.070% | 3.070% | 3.070% |
| 8 | decode 2048 | 2.213% | 2.213% | 2.213% |

The repaired K=1 connected 8-by-4 macro has an area premium of **3.8666%** at the same 10 ns constraint. It exceeds all twelve K=1 workload allowances. Thus this cross-scale sensitivity comparison supplies no net area-times-cycle win. K=4/8 physical comparisons are pending; both CC and direct baselines receive the same architecture choices.

## Limits

The cost uses serial weight/input phases, full input candidate delivery, nonuniform issue calendars and explicit dynamic attention. It does not price SRAM banking, global-array wiring, calendar control, nonlinear operations, output burst ports or energy. The physical macro is 8-by-4; the execution model is 128-by-128. A ratio between them is a sensitivity study, not measured whole-chip acceleration. A final comparison must allow the strongest eligible baseline to choose its own hardware setting.

- [Protocol](STRONG_CONTROL_SCHEDULE_PROTOCOL.md)
- [Audited summary](results/strong_control_schedule_summary.json)
- [Connected hardware](CONNECTED_TILE_REPORT.md)
