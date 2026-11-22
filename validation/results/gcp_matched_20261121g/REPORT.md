# Coupled-channel versus CC: matched static work

Development experiment; one calibration seed. Every pair has identical scientific source,
tokens, checkpoint and per-layer calibration covariance hashes. CC retains 75% of FC2;
the compensated channel control retains 87.5% and permits coupled FC1 compaction.
Both save the same static FFN work and tile products. Biases, input service, fill/drain,
selector area, metadata and memory-system costs are not a latency/area match.
Packed 128-column counts allow groups to straddle tile boundaries; the separate
quality-frontier report also shows a conservative 126-lane group-aligned mapping.

| Model | CC grouping | Dataset | Channel change from dense | CC change from dense | CC vs channel (95% descriptive interval) |
|---|---|---|---:|---:|---:|
| facebook/opt-125m | nm_wanda_lsa_ls | wikitext_validation | +4.418% | -2.374% | -6.505% [-7.290, -5.725] |
| facebook/opt-125m | nm_wanda_lsa_ls | c4_development | +5.085% | +0.452% | -4.408% [-5.266, -3.611] |
| facebook/opt-125m | nm_ria_lsa_ls | wikitext_validation | +4.418% | -1.655% | -5.816% [-6.612, -5.003] |
| facebook/opt-125m | nm_ria_lsa_ls | c4_development | +5.085% | +0.454% | -4.407% [-5.227, -3.621] |
| facebook/opt-1.3b | nm_wanda_lsa_ls | wikitext_validation | +6.251% | -2.544% | -8.277% [-9.268, -7.296] |
| facebook/opt-1.3b | nm_wanda_lsa_ls | c4_development | +6.388% | +0.364% | -5.662% [-6.715, -4.788] |
| facebook/opt-1.3b | nm_ria_lsa_ls | wikitext_validation | +6.251% | -2.577% | -8.309% [-9.273, -7.314] |
| facebook/opt-1.3b | nm_ria_lsa_ls | c4_development | +6.388% | +0.329% | -5.695% [-6.742, -4.798] |
| facebook/opt-2.7b | nm_wanda_lsa_ls | wikitext_validation | +9.055% | -2.950% | -11.008% [-11.880, -10.147] |
| facebook/opt-2.7b | nm_wanda_lsa_ls | c4_development | +6.942% | +0.282% | -6.228% [-7.064, -5.423] |
| facebook/opt-2.7b | nm_ria_lsa_ls | wikitext_validation | +9.055% | -2.239% | -10.356% [-11.199, -9.503] |
| facebook/opt-2.7b | nm_ria_lsa_ls | c4_development | +6.942% | +0.308% | -6.203% [-7.034, -5.412] |

Negative CC-versus-channel differences favor CC. Intervals resample paired
WikiText blocks/C4 documents, not calibration seeds; they are descriptive, not confirmation.

| Model | Static FFN tiles, both methods | Whole-model linear MAC saving, both methods |
|---|---:|---:|
| facebook/opt-125m | 3024 | 5.729% |
| facebook/opt-1.3b | 43008 | 7.679% |
| facebook/opt-2.7b | 89600 | 7.928% |

The channel runner records FC2-only masked execution. The table also credits its
algebraically removable FC1 rows; this is why its coupled saving is twice the raw FC2
saving. An independent tiny-model compaction test passed. Reference kernels are dense.

Quality advantages do not yet establish a new method or cost-effective hardware.
Strong method-specific baselines, quality-matched cost curves, multiple calibration seeds,
fresh confirmation and downstream tasks remain necessary. Preserve losing comparisons.

## Descriptive change in the CC/channel quality gap

Negative contrasts mean that CC gains a larger quality advantage over this channel
control at the next size. This is different from claiming CC itself always has
less compression loss as size grows. These post-hoc descriptions are not a new
confirmation gate or a causal scaling law. Width, depth and head fraction also change.

| Sizes | CC control | Dataset | Change in CC-minus-channel loss (nats) | Paired 95% interval |
|---|---|---|---:|---:|
| facebook/opt-125m -> facebook/opt-1.3b | nm_wanda_lsa_ls | wikitext_validation | -0.019136 | [-0.024462, -0.013756] |
| facebook/opt-125m -> facebook/opt-1.3b | nm_wanda_lsa_ls | c4_development | -0.013199 | [-0.018743, -0.008126] |
| facebook/opt-125m -> facebook/opt-1.3b | nm_ria_lsa_ls | wikitext_validation | -0.026826 | [-0.032352, -0.021434] |
| facebook/opt-125m -> facebook/opt-1.3b | nm_ria_lsa_ls | c4_development | -0.013566 | [-0.019194, -0.008531] |
| facebook/opt-1.3b -> facebook/opt-2.7b | nm_wanda_lsa_ls | wikitext_validation | -0.030221 | [-0.035059, -0.025770] |
| facebook/opt-1.3b -> facebook/opt-2.7b | nm_wanda_lsa_ls | c4_development | -0.006020 | [-0.010252, -0.001268] |
| facebook/opt-1.3b -> facebook/opt-2.7b | nm_ria_lsa_ls | wikitext_validation | -0.022573 | [-0.027948, -0.017635] |
| facebook/opt-1.3b -> facebook/opt-2.7b | nm_ria_lsa_ls | c4_development | -0.005407 | [-0.010125, -0.000237] |