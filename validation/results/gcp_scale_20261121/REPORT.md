# One-shot FFN-output compression: scale characterization

All completed established-control endpoints are included. Missing model indices: []. No result is imputed.

One calibration seed, development data, identical within-family tokens and scientific source hashes.
Uniform 3:4 FFN output support, one LS fit, zero gradient updates; all other weights remain dense.
Intervals describe paired evaluation windows, not variation over calibration seeds.

| Model | Precision | Method | Dataset | Dense PPL | Compressed PPL | Change (95% descriptive interval) |
|---|---|---|---|---:|---:|---:|
| facebook/opt-125m | float16 | nm_ria_lsa_ls | c4_development | 25.9885 | 26.1064 | +0.454% [+0.343, +0.580] |
| facebook/opt-125m | float16 | nm_ria_lsa_ls | wikitext_validation | 28.8029 | 28.3262 | -1.655% [-1.812, -1.492] |
| facebook/opt-125m | float16 | nm_wanda_lsa_ls | c4_development | 25.9885 | 26.1059 | +0.452% [+0.356, +0.554] |
| facebook/opt-125m | float16 | nm_wanda_lsa_ls | wikitext_validation | 28.8029 | 28.1189 | -2.374% [-2.582, -2.164] |
| facebook/opt-1.3b | float16 | nm_ria_lsa_ls | c4_development | 15.5853 | 15.6367 | +0.329% [+0.241, +0.418] |
| facebook/opt-1.3b | float16 | nm_ria_lsa_ls | wikitext_validation | 15.1263 | 14.7364 | -2.577% [-2.777, -2.378] |
| facebook/opt-1.3b | float16 | nm_wanda_lsa_ls | c4_development | 15.5853 | 15.6421 | +0.364% [+0.263, +0.468] |
| facebook/opt-1.3b | float16 | nm_wanda_lsa_ls | wikitext_validation | 15.1263 | 14.7415 | -2.544% [-2.728, -2.357] |
| facebook/opt-2.7b | float16 | nm_ria_lsa_ls | c4_development | 14.0159 | 14.0592 | +0.308% [+0.212, +0.406] |
| facebook/opt-2.7b | float16 | nm_ria_lsa_ls | wikitext_validation | 12.8067 | 12.5201 | -2.239% [-2.454, -2.042] |
| facebook/opt-2.7b | float16 | nm_wanda_lsa_ls | c4_development | 14.0159 | 14.0554 | +0.282% [+0.189, +0.371] |
| facebook/opt-2.7b | float16 | nm_wanda_lsa_ls | wikitext_validation | 12.8067 | 12.4290 | -2.950% [-3.207, -2.723] |
| Qwen/Qwen2.5-0.5B | bfloat16 | nm_ria_lsa_ls | c4_development | 19.1173 | 19.5188 | +2.100% [+1.837, +2.379] |
| Qwen/Qwen2.5-0.5B | bfloat16 | nm_ria_lsa_ls | wikitext_validation | 13.6484 | 14.0334 | +2.821% [+2.674, +2.959] |
| Qwen/Qwen2.5-0.5B | bfloat16 | nm_wanda_lsa_ls | c4_development | 19.1173 | 19.5048 | +2.027% [+1.777, +2.305] |
| Qwen/Qwen2.5-0.5B | bfloat16 | nm_wanda_lsa_ls | wikitext_validation | 13.6484 | 14.0476 | +2.925% [+2.757, +3.088] |
| Qwen/Qwen2.5-1.5B | bfloat16 | nm_ria_lsa_ls | c4_development | 14.5951 | 14.8881 | +2.008% [+1.667, +2.430] |
| Qwen/Qwen2.5-1.5B | bfloat16 | nm_ria_lsa_ls | wikitext_validation | 10.1060 | 10.3067 | +1.986% [+1.788, +2.193] |
| Qwen/Qwen2.5-1.5B | bfloat16 | nm_wanda_lsa_ls | c4_development | 14.5951 | 14.8764 | +1.927% [+1.598, +2.334] |
| Qwen/Qwen2.5-1.5B | bfloat16 | nm_wanda_lsa_ls | wikitext_validation | 10.1060 | 10.3248 | +2.166% [+1.963, +2.364] |
| Qwen/Qwen2.5-3B | bfloat16 | nm_ria_lsa_ls | c4_development | 12.5859 | 12.8052 | +1.742% [+1.311, +2.366] |
| Qwen/Qwen2.5-3B | bfloat16 | nm_ria_lsa_ls | wikitext_validation | 8.4544 | 8.6169 | +1.922% [+1.755, +2.088] |
| Qwen/Qwen2.5-3B | bfloat16 | nm_wanda_lsa_ls | c4_development | 12.5859 | 12.7957 | +1.667% [+1.293, +2.222] |
| Qwen/Qwen2.5-3B | bfloat16 | nm_wanda_lsa_ls | wikitext_validation | 8.4544 | 8.6334 | +2.116% [+1.987, +2.264] |

## Within-family changes in compression penalty

Negative differences support lower compression loss in the larger model. These paired
differences subtract each model's dense loss first; raw dense PPL improvements do not count.

| Method | Dataset | Smaller -> larger | Change in penalty (nats/token) | Descriptive 95% interval |
|---|---|---|---:|---:|
| nm_wanda_lsa_ls | wikitext_validation | facebook/opt-125m -> facebook/opt-1.3b | -0.001735 | [-0.003547, +0.000353] |
| nm_wanda_lsa_ls | wikitext_validation | facebook/opt-1.3b -> facebook/opt-2.7b | -0.004177 | [-0.006030, -0.002597] |
| nm_wanda_lsa_ls | c4_development | facebook/opt-125m -> facebook/opt-1.3b | -0.000872 | [-0.001861, +0.000121] |
| nm_wanda_lsa_ls | c4_development | facebook/opt-1.3b -> facebook/opt-2.7b | -0.000824 | [-0.001757, +0.000031] |
| nm_ria_lsa_ls | wikitext_validation | facebook/opt-125m -> facebook/opt-1.3b | -0.009425 | [-0.011017, -0.007689] |
| nm_ria_lsa_ls | wikitext_validation | facebook/opt-1.3b -> facebook/opt-2.7b | +0.003472 | [+0.001732, +0.005105] |
| nm_ria_lsa_ls | c4_development | facebook/opt-125m -> facebook/opt-1.3b | -0.001239 | [-0.002202, -0.000234] |
| nm_ria_lsa_ls | c4_development | facebook/opt-1.3b -> facebook/opt-2.7b | -0.000211 | [-0.001040, +0.000588] |
| nm_wanda_lsa_ls | wikitext_validation | Qwen/Qwen2.5-0.5B -> Qwen/Qwen2.5-1.5B | -0.007407 | [-0.009480, -0.005150] |
| nm_wanda_lsa_ls | wikitext_validation | Qwen/Qwen2.5-1.5B -> Qwen/Qwen2.5-3B | -0.000483 | [-0.002116, +0.001046] |
| nm_wanda_lsa_ls | c4_development | Qwen/Qwen2.5-0.5B -> Qwen/Qwen2.5-1.5B | -0.000977 | [-0.003282, +0.001768] |
| nm_wanda_lsa_ls | c4_development | Qwen/Qwen2.5-1.5B -> Qwen/Qwen2.5-3B | -0.002561 | [-0.005302, +0.000647] |
| nm_ria_lsa_ls | wikitext_validation | Qwen/Qwen2.5-0.5B -> Qwen/Qwen2.5-1.5B | -0.008146 | [-0.010099, -0.005974] |
| nm_ria_lsa_ls | wikitext_validation | Qwen/Qwen2.5-1.5B -> Qwen/Qwen2.5-3B | -0.000630 | [-0.002128, +0.000922] |
| nm_ria_lsa_ls | c4_development | Qwen/Qwen2.5-0.5B -> Qwen/Qwen2.5-1.5B | -0.000902 | [-0.003451, +0.002308] |
| nm_ria_lsa_ls | c4_development | Qwen/Qwen2.5-1.5B -> Qwen/Qwen2.5-3B | -0.002608 | [-0.005331, +0.000822] |

## Observed three-size monotonicity

| Family | Method | Dataset | Complete curve | Penalty never increases |
|---|---|---|---|---|
| opt | nm_wanda_lsa_ls | wikitext_validation | True | True |
| opt | nm_wanda_lsa_ls | c4_development | True | True |
| opt | nm_ria_lsa_ls | wikitext_validation | True | False |
| opt | nm_ria_lsa_ls | c4_development | True | True |
| qwen2 | nm_wanda_lsa_ls | wikitext_validation | True | True |
| qwen2 | nm_wanda_lsa_ls | c4_development | True | True |
| qwen2 | nm_ria_lsa_ls | wikitext_validation | True | True |
| qwen2 | nm_ria_lsa_ls | c4_development | True | True |

## Interpretation limits

- Do not compare raw PPL across families or claim a causal parameter-count effect.
- All specified sizes must complete before assessing an observed three-size trend.
- Point-estimate monotonicity does not establish a monotonic scaling law.
  Inspect the paired adjacent-size intervals, including those crossing zero.
- A favorable trend is neither a novel method nor a cost-matched hardware win.
- Dense reference kernels were used: no GPU speedup is measured.
- Earlier OBS grouping candidates failed their gate; this scale study does not promote them.
- Full precision, source/token identities, raw window losses and actual GPU are in the input records.

Historical Qwen records contain a stale descriptive `gated: false` flag.
The actual models use gated MLPs; all linear MACs were counted from instantiated
modules. See the [metadata erratum](../../cluster_scale/CATALOG_METADATA_ERRATUM.md).
