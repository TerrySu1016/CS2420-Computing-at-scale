# Frozen independent confirmation: complete report

All declared endpoint constructions, cost checks, reserved/standard PPL evaluations and full downstream tasks completed. The recipe family was sealed before predictions; no endpoint was selected again using confirmation losses. Completion is not a claim of superiority.

The primary opportunity workload is prefill 128 with 256 FP16 input words per clock. All twelve workloads and every declared direct comparator remain below. Physical cost means post-repair standard-cell instance area times modeled cycles, joining 8-by-4 connected circuits to a 128-by-128 logical schedule. It is not a measured whole-chip footprint, latency or energy result.

## PPL: every endpoint and dataset

| Endpoint | Reserved C4 | Ratio to dense | WT-2 test | Ratio to dense | Official C4 validation | Ratio to dense |
|---|---:|---:|---:|---:|---:|---:|
| opt-125m / dense / 1 / seed None | 24.243258 | 1.000000 | 27.655869 | 1.000000 | 26.563981 | 1.000000 |
| opt-125m / cc_batch_obs / 0.82 / seed 5 | 26.039111 | 1.074076 | 29.723661 | 1.074769 | 28.870400 | 1.086825 |
| opt-125m / cc_batch_obs / 0.82 / seed 6 | 25.965949 | 1.071059 | 29.668470 | 1.072773 | 28.825766 | 1.085145 |
| opt-125m / cc_batch_obs / 0.82 / seed 7 | 26.045668 | 1.074347 | 29.464030 | 1.065381 | 28.904448 | 1.088107 |
| opt-125m / heads_ffn / 0.825 / seed 5 | 26.169705 | 1.079463 | 30.239141 | 1.093408 | 29.327311 | 1.104025 |
| opt-125m / heads_ffn / 0.825 / seed 6 | 26.045714 | 1.074349 | 30.357948 | 1.097704 | 29.178733 | 1.098432 |
| opt-125m / heads_ffn / 0.825 / seed 7 | 26.265784 | 1.083426 | 30.069535 | 1.087275 | 29.074359 | 1.094503 |
| opt-350m / dense / 1 / seed None | 20.351180 | 1.000000 | 22.002206 | 1.000000 | 22.589611 | 1.000000 |
| opt-350m / cc_batch_obs / 0.875 / seed 5 | 21.718715 | 1.067197 | 23.855358 | 1.084226 | 24.337935 | 1.077395 |
| opt-350m / cc_batch_obs / 0.875 / seed 6 | 21.648841 | 1.063763 | 23.499449 | 1.068050 | 24.259590 | 1.073927 |
| opt-350m / cc_batch_obs / 0.875 / seed 7 | 21.672620 | 1.064932 | 23.845689 | 1.083786 | 24.277694 | 1.074728 |
| opt-350m / heads_ffn / 0.875 / seed 5 | 21.611628 | 1.061935 | 23.884523 | 1.085551 | 24.228975 | 1.072572 |
| opt-350m / heads_ffn / 0.875 / seed 6 | 21.548930 | 1.058854 | 23.722803 | 1.078201 | 24.270775 | 1.074422 |
| opt-350m / heads_ffn / 0.875 / seed 7 | 21.669006 | 1.064754 | 23.871228 | 1.084947 | 24.312070 | 1.076250 |
| opt-125m / heads_ffn / 0.85 / seed 5 | 25.488134 | 1.051349 | 28.811263 | 1.041778 | 28.342925 | 1.066968 |
| opt-125m / heads_ffn / 0.85 / seed 6 | 25.484543 | 1.051201 | 28.980319 | 1.047890 | 28.387726 | 1.068655 |
| opt-125m / heads_ffn / 0.85 / seed 7 | 25.558712 | 1.054261 | 28.854494 | 1.043341 | 28.355381 | 1.067437 |
| opt-350m / heads_ffn / 0.9 / seed 5 | 21.208361 | 1.042119 | 23.301390 | 1.059048 | 23.728013 | 1.050395 |
| opt-350m / heads_ffn / 0.9 / seed 6 | 21.151075 | 1.039305 | 23.137948 | 1.051619 | 23.794052 | 1.053318 |
| opt-350m / heads_ffn / 0.9 / seed 7 | 21.241643 | 1.043755 | 22.994933 | 1.045119 | 23.868544 | 1.056616 |

Reserved C4 contains 256 project-held-out document windows sampled from the cached training shard, distinct from official C4 validation. FP32 cross-entropy on FP16 logits is primary. Standard concatenated windows are not independent documents.

## All declared paired contrasts

NLL rows report PPL ratios. Accuracy rows report percentage-point differences. Intervals use 50,000 paired unit-bootstrap draws and the frozen Bonferroni family sizes, conditional on the three fixed compression pipelines. They do not infer a population distribution of compression seeds.

| Contrast | Estimate | Family-wise 95% interval | Seeds 5 / 6 / 7 | Threshold | Every point passes | Conditional-average interval passes |
|---|---:|---|---|---:|---|---|
| opt125m_obs_parallel_r08200_ppl_eligibility | 1.073160 | [1.067367, 1.079816] | 1.074076 / 1.071059 / 1.074347 | 1.100000 | True | True |
| opt125m_obs_parallel_r08200_piqa_vs_dense | -0.145085 | [-1.595938, 1.360174] | -0.380849 / 0.217628 / -0.272035 | -2.000000 | True | True |
| opt125m_obs_parallel_r08200_hellaswag_vs_dense | -0.325300 | [-0.926110, 0.282148] | -0.278829 / -0.537741 / -0.159331 | -2.000000 | True | True |
| opt125m_obs_parallel_r08200_arc_easy_vs_dense | -0.505051 | [-1.837823, 0.771605] | -0.252525 / -0.757576 / -0.505051 | -2.000000 | True | True |
| opt125m_heads_ffn_r08250_ppl_eligibility | 1.079073 | [1.070193, 1.089741] | 1.079463 / 1.074349 / 1.083426 | 1.100000 | True | True |
| opt125m_heads_ffn_r08250_piqa_vs_dense | -0.616612 | [-2.067465, 0.870511] | -0.544070 / -0.054407 / -1.251360 | -2.000000 | True | False |
| opt125m_heads_ffn_r08250_hellaswag_vs_dense | -0.441479 | [-1.052247, 0.156011] | -0.557658 / -0.238996 / -0.527783 | -2.000000 | True | True |
| opt125m_heads_ffn_r08250_arc_easy_vs_dense | -1.150393 | [-2.441077, 0.140292] | -1.599327 / -0.715488 / -1.136364 | -2.000000 | True | False |
| opt125m_cc_vs_heads_ffn_r08250_ppl | 0.994520 | [0.990269, 0.998348] | 0.995010 / 0.996938 / 0.991620 | 1.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08250_piqa | 0.471527 | [-0.834240, 1.801490] | 0.163221 / 0.272035 / 0.979325 | -2.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08250_hellaswag | 0.116179 | [-0.412714, 0.653920] | 0.278829 / -0.298745 / 0.368452 | -2.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08250_arc_easy | 0.645342 | [-0.495709, 1.837823] | 1.346801 / -0.042088 / 0.631313 | -2.000000 | True | True |
| opt350m_obs_parallel_r08750_ppl_eligibility | 1.065296 | [1.060312, 1.070941] | 1.067197 / 1.063763 / 1.064932 | 1.100000 | True | True |
| opt350m_obs_parallel_r08750_piqa_vs_dense | -0.253899 | [-1.704752, 1.215089] | -0.326442 / 0.000000 / -0.435256 | -2.000000 | True | True |
| opt350m_obs_parallel_r08750_hellaswag_vs_dense | -1.161787 | [-1.757068, -0.580894] | -1.055567 / -1.294563 / -1.135232 | -2.000000 | True | True |
| opt350m_obs_parallel_r08750_arc_easy_vs_dense | -0.953984 | [-2.328844, 0.406846] | -0.715488 / -1.346801 / -0.799663 | -2.000000 | True | False |
| opt350m_heads_ffn_r08750_ppl_eligibility | 1.061845 | [1.053156, 1.072744] | 1.061935 / 1.058854 / 1.064754 | 1.100000 | True | True |
| opt350m_heads_ffn_r08750_piqa_vs_dense | -1.070004 | [-2.393906, 0.253899] | -1.088139 / -1.523395 / -0.598477 | -2.000000 | True | False |
| opt350m_heads_ffn_r08750_hellaswag_vs_dense | -0.926110 | [-1.488197, -0.378411] | -0.816570 / -1.035650 / -0.926110 | -2.000000 | True | True |
| opt350m_heads_ffn_r08750_arc_easy_vs_dense | -1.108305 | [-2.483165, 0.294613] | -1.178451 / -0.968013 / -1.178451 | -2.000000 | True | False |
| opt350m_cc_vs_heads_ffn_r08750_ppl | 1.003250 | [0.996938, 1.008258] | 1.004955 / 1.004637 / 1.000167 | 1.000000 | False | False |
| opt350m_cc_vs_heads_ffn_r08750_piqa | 0.816104 | [-0.489663, 2.158143] | 0.761697 / 1.523395 / 0.163221 | -2.000000 | True | True |
| opt350m_cc_vs_heads_ffn_r08750_hellaswag | -0.235677 | [-0.764569, 0.285468] | -0.238996 / -0.258913 / -0.209122 | -2.000000 | True | True |
| opt350m_cc_vs_heads_ffn_r08750_arc_easy | 0.154321 | [-1.122334, 1.430976] | 0.462963 / -0.378788 / 0.378788 | -2.000000 | True | True |
| opt125m_heads_ffn_r08500_ppl_eligibility | 1.052269 | [1.045027, 1.061097] | 1.051349 / 1.051201 / 1.054261 | 1.100000 | True | True |
| opt125m_heads_ffn_r08500_piqa_vs_dense | -0.108814 | [-1.384370, 1.215089] | 0.108814 / -0.108814 / -0.326442 | -2.000000 | True | True |
| opt125m_heads_ffn_r08500_hellaswag_vs_dense | -0.172608 | [-0.714778, 0.355175] | -0.358494 / -0.129456 / -0.029875 | -2.000000 | True | True |
| opt125m_heads_ffn_r08500_arc_easy_vs_dense | -0.659371 | [-1.837823, 0.547138] | -0.378788 / -0.462963 / -1.136364 | -2.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_ppl | 1.019852 | [1.016290, 1.023025] | 1.021617 / 1.018890 / 1.019052 | 1.000000 | False | False |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_piqa | -0.036271 | [-1.293692, 1.196953] | -0.489663 / 0.326442 / 0.054407 | -2.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_hellaswag | -0.152692 | [-0.664988, 0.371772] | 0.079665 / -0.408285 / -0.129456 | -2.000000 | True | True |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_arc_easy | 0.154321 | [-0.953984, 1.262626] | 0.126263 / -0.294613 / 0.631313 | -2.000000 | True | True |
| opt350m_heads_ffn_r09000_ppl_eligibility | 1.041725 | [1.036022, 1.048253] | 1.042119 / 1.039305 / 1.043755 | 1.100000 | True | True |
| opt350m_heads_ffn_r09000_piqa_vs_dense | -0.544070 | [-1.813565, 0.761697] | -0.489663 / -0.761697 / -0.380849 | -2.000000 | True | True |
| opt350m_heads_ffn_r09000_hellaswag_vs_dense | -0.683795 | [-1.175065, -0.194735] | -0.687114 / -0.637323 / -0.726947 | -2.000000 | True | True |
| opt350m_heads_ffn_r09000_arc_easy_vs_dense | -1.024130 | [-2.300786, 0.243184] | -0.673401 / -0.757576 / -1.641414 | -2.000000 | True | False |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_ppl | 1.022628 | [1.018887, 1.025977] | 1.024064 / 1.023534 / 1.020289 | 1.000000 | False | False |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_piqa | 0.290170 | [-1.051868, 1.632209] | 0.163221 / 0.761697 / -0.054407 | -2.000000 | True | True |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_hellaswag | -0.477992 | [-1.016843, 0.043152] | -0.368452 / -0.657240 / -0.408285 | -2.000000 | True | True |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_arc_easy | 0.070146 | [-1.192480, 1.332772] | -0.042088 / -0.589226 / 0.841751 | -2.000000 | True | True |

## Full downstream metrics

All tasks use zero demonstrations. PIQA raw accuracy, HellaSwag normalized accuracy and ARC-Easy normalized accuracy are primary; both metrics are retained.

| Endpoint | PIQA raw / normalized (%) | HellaSwag raw / normalized (%) | ARC-Easy raw / normalized (%) |
|---|---|---|---|
| opt-125m / dense / 1 / seed None | 62.840044 / 62.023939 | 29.177455 / 31.348337 | 43.518519 / 39.983165 |
| opt-125m / cc_batch_obs / 0.82 / seed 5 | 62.459195 / 61.588683 | 28.570006 / 31.069508 | 43.686869 / 39.730640 |
| opt-125m / cc_batch_obs / 0.82 / seed 6 | 63.057671 / 61.860718 | 28.629755 / 30.810595 | 43.139731 / 39.225589 |
| opt-125m / cc_batch_obs / 0.82 / seed 7 | 62.568009 / 61.860718 | 28.699462 / 31.189006 | 43.265993 / 39.478114 |
| opt-125m / heads_ffn / 0.825 / seed 5 | 62.295974 / 61.153428 | 28.739295 / 30.790679 | 42.845118 / 38.383838 |
| opt-125m / heads_ffn / 0.825 / seed 6 | 62.785637 / 62.187160 | 28.679546 / 31.109341 | 43.602694 / 39.267677 |
| opt-125m / heads_ffn / 0.825 / seed 7 | 61.588683 / 61.207835 | 28.530173 / 30.820554 | 43.181818 / 38.846801 |
| opt-350m / dense / 1 / seed None | 64.417845 / 64.581066 | 32.015535 / 36.705835 | 44.023569 / 40.319865 |
| opt-350m / cc_batch_obs / 0.875 / seed 5 | 64.091404 / 64.254625 | 31.437961 / 35.650269 | 42.971380 / 39.604377 |
| opt-350m / cc_batch_obs / 0.875 / seed 6 | 64.417845 / 63.329706 | 31.298546 / 35.411273 | 43.181818 / 38.973064 |
| opt-350m / cc_batch_obs / 0.875 / seed 7 | 63.982590 / 63.928183 | 31.378212 / 35.570603 | 42.845118 / 39.520202 |
| opt-350m / heads_ffn / 0.875 / seed 5 | 63.329706 / 64.472252 | 31.657040 / 35.889265 | 43.181818 / 39.141414 |
| opt-350m / heads_ffn / 0.875 / seed 6 | 62.894450 / 63.656148 | 31.268672 / 35.670185 | 42.929293 / 39.351852 |
| opt-350m / heads_ffn / 0.875 / seed 7 | 63.819369 / 64.145811 | 31.617208 / 35.779725 | 43.392256 / 39.141414 |
| opt-125m / heads_ffn / 0.85 / seed 5 | 62.948857 / 61.479869 | 28.659630 / 30.989843 | 43.434343 / 39.604377 |
| opt-125m / heads_ffn / 0.85 / seed 6 | 62.731230 / 62.023939 | 28.968333 / 31.218881 | 43.771044 / 39.520202 |
| opt-125m / heads_ffn / 0.85 / seed 7 | 62.513602 / 62.023939 | 28.689504 / 31.318462 | 43.476431 / 38.846801 |
| opt-350m / heads_ffn / 0.9 / seed 5 | 63.928183 / 64.254625 | 31.706831 / 36.018721 | 43.350168 / 39.646465 |
| opt-350m / heads_ffn / 0.9 / seed 6 | 63.656148 / 64.036997 | 31.736706 / 36.068512 | 43.476431 / 39.562290 |
| opt-350m / heads_ffn / 0.9 / seed 7 | 64.036997 / 63.873776 | 31.706831 / 35.978889 | 43.223906 / 38.678451 |

## Actual-cost and idealized-service comparisons

Each cell below retains the three seed-specific ratios in order 5 / 6 / 7. A ratio below one favors CC. The oracle grants free row-dependent input selection and the measured direct cell area; this area is a reference assumption, not a proven global lower bound. Quality feasibility must be checked separately.

| Pair | Workload | Cell-area-times-cycle ratio | Modeled cycle ratio at imposed footprint | Synthetic zero-selection-premium ratio |
|---|---|---|---|---|
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_128_b64 | 1.116356 / 1.113647 / 1.115115 | 1.090240 / 1.087595 / 1.089028 | 1.008098 / 1.005561 / 1.006853 |
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_128_b128 | 1.060558 / 1.057902 / 1.059822 | 1.035748 / 1.033153 / 1.035028 | 1.006900 / 1.004363 / 1.006184 |
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_128_b256 | 1.035181 / 1.032567 / 1.034439 | 1.010964 / 1.008411 / 1.010239 | 1.006900 / 1.004363 / 1.006184 |
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_2048_b64 | 1.264575 / 1.220424 / 1.261430 | 1.234992 / 1.191873 / 1.231920 | 1.108176 / 1.069384 / 1.105253 |
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_2048_b128 | 1.250616 / 1.201201 / 1.248627 | 1.221359 / 1.173100 / 1.219417 | 1.120516 / 1.076237 / 1.118749 |
| opt125m_cc_vs_heads_ffn_r08250_cost | prefill_2048_b256 | 1.147926 / 1.102564 / 1.146116 | 1.121071 / 1.076770 / 1.119303 | 1.120516 / 1.076237 / 1.118749 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_128_b64 | 1.031014 / 1.029091 / 1.031776 | 1.006895 / 1.005016 / 1.007639 | 1.001673 / 0.999811 / 1.002420 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_128_b128 | 1.031014 / 1.029091 / 1.031776 | 1.006895 / 1.005016 / 1.007639 | 1.001673 / 0.999811 / 1.002420 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_128_b256 | 1.031014 / 1.029091 / 1.031776 | 1.006895 / 1.005016 / 1.007639 | 1.001673 / 0.999811 / 1.002420 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_2048_b64 | 1.089782 / 1.065789 / 1.099677 | 1.064287 / 1.040856 / 1.073951 | 1.060344 / 1.037004 / 1.069977 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_2048_b128 | 1.089782 / 1.065789 / 1.099677 | 1.064287 / 1.040856 / 1.073951 | 1.060344 / 1.037004 / 1.069977 |
| opt125m_cc_vs_heads_ffn_r08250_cost | decode_2048_b256 | 1.089782 / 1.065789 / 1.099677 | 1.064287 / 1.040856 / 1.073951 | 1.060344 / 1.037004 / 1.069977 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_128_b64 | 1.119580 / 1.114598 / 1.118948 | 1.093389 / 1.088523 / 1.092772 | 1.007388 / 1.005008 / 1.007696 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_128_b128 | 1.062298 / 1.059177 / 1.062336 | 1.037446 / 1.034398 / 1.037484 | 1.007432 / 1.005075 / 1.007804 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_128_b256 | 1.035243 / 1.032818 / 1.035611 | 1.011024 / 1.008657 / 1.011384 | 1.007432 / 1.005075 / 1.007804 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_2048_b64 | 1.223448 / 1.190630 / 1.229780 | 1.194826 / 1.162776 / 1.201010 | 1.085998 / 1.058448 / 1.092604 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_2048_b128 | 1.214467 / 1.177975 / 1.222860 | 1.186056 / 1.150417 / 1.194252 | 1.100567 / 1.068135 / 1.108546 |
| opt350m_cc_vs_heads_ffn_r08750_cost | prefill_2048_b256 | 1.127379 / 1.094157 / 1.135551 | 1.101005 / 1.068560 / 1.108986 | 1.100567 / 1.068135 / 1.108546 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_128_b64 | 1.034858 / 1.033129 / 1.035270 | 1.010649 / 1.008960 / 1.011051 | 1.005563 / 1.003888 / 1.005983 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_128_b128 | 1.034858 / 1.033129 / 1.035270 | 1.010649 / 1.008960 / 1.011051 | 1.005563 / 1.003888 / 1.005983 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_128_b256 | 1.034858 / 1.033129 / 1.035270 | 1.010649 / 1.008960 / 1.011051 | 1.005563 / 1.003888 / 1.005983 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_2048_b64 | 1.097109 / 1.075304 / 1.102683 | 1.071444 / 1.050148 / 1.076887 | 1.067583 / 1.046368 / 1.073022 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_2048_b128 | 1.097109 / 1.075304 / 1.102683 | 1.071444 / 1.050148 / 1.076887 | 1.067583 / 1.046368 / 1.073022 |
| opt350m_cc_vs_heads_ffn_r08750_cost | decode_2048_b256 | 1.097109 / 1.075304 / 1.102683 | 1.071444 / 1.050148 / 1.076887 | 1.067583 / 1.046368 / 1.073022 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_128_b64 | 1.088766 / 1.087259 / 1.089973 | 1.063295 / 1.061824 / 1.064474 | 0.983183 / 0.981734 / 0.984152 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_128_b128 | 1.035411 / 1.033897 / 1.036451 | 1.011189 / 1.009710 / 1.012205 | 0.983025 / 0.981573 / 0.983996 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_128_b256 | 1.010635 / 1.009137 / 1.011628 | 0.986992 / 0.985529 / 0.987962 | 0.983025 / 0.981573 / 0.983996 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_2048_b64 | 1.205416 / 1.181028 / 1.222506 | 1.177217 / 1.153399 / 1.193907 | 1.056334 / 1.034863 / 1.071149 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_2048_b128 | 1.190327 / 1.163006 / 1.209251 | 1.162480 / 1.135799 / 1.180962 | 1.066498 / 1.042016 / 1.083469 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | prefill_2048_b256 | 1.092587 / 1.067505 / 1.109972 | 1.067027 / 1.042532 / 1.084005 | 1.066498 / 1.042016 / 1.083469 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_128_b64 | 1.009836 / 1.008726 / 1.010567 | 0.986212 / 0.985127 / 0.986926 | 0.981098 / 0.980025 / 0.981814 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_128_b128 | 1.009836 / 1.008726 / 1.010567 | 0.986212 / 0.985127 / 0.986926 | 0.981098 / 0.980025 / 0.981814 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_128_b256 | 1.009836 / 1.008726 / 1.010567 | 0.986212 / 0.985127 / 0.986926 | 0.981098 / 0.980025 / 0.981814 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_2048_b64 | 1.055255 / 1.041630 / 1.064530 | 1.030569 / 1.017262 / 1.039627 | 1.026750 / 1.013497 / 1.035779 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_2048_b128 | 1.055255 / 1.041630 / 1.064530 | 1.030569 / 1.017262 / 1.039627 | 1.026750 / 1.013497 / 1.035779 |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin_cost | decode_2048_b256 | 1.055255 / 1.041630 / 1.064530 | 1.030569 / 1.017262 / 1.039627 | 1.026750 / 1.013497 / 1.035779 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_128_b64 | 1.090546 / 1.085748 / 1.089565 | 1.065034 / 1.060348 / 1.064076 | 0.981263 / 0.978995 / 0.981234 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_128_b128 | 1.035080 / 1.032093 / 1.034758 | 1.010865 / 1.007948 / 1.010551 | 0.981620 / 0.979375 / 0.981642 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_128_b256 | 1.008718 / 1.006409 / 1.008727 | 0.985120 / 0.982865 / 0.985129 | 0.981620 / 0.979375 / 0.981642 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_2048_b64 | 1.189745 / 1.158622 / 1.190760 | 1.161912 / 1.131517 / 1.162903 | 1.056082 / 1.029994 / 1.057936 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_2048_b128 | 1.181244 / 1.146659 / 1.183400 | 1.153610 / 1.119834 / 1.155715 | 1.070460 / 1.039740 / 1.072775 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | prefill_2048_b256 | 1.096539 / 1.065069 / 1.098908 | 1.070886 / 1.040153 / 1.073200 | 1.070460 / 1.039740 / 1.072775 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_128_b64 | 1.009378 / 1.007732 / 1.009495 | 0.985764 / 0.984158 / 0.985879 | 0.980804 / 0.979210 / 0.980938 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_128_b128 | 1.009378 / 1.007732 / 1.009495 | 0.985764 / 0.984158 / 0.985879 | 0.980804 / 0.979210 / 0.980938 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_128_b256 | 1.009378 / 1.007732 / 1.009495 | 0.985764 / 0.984158 / 0.985879 | 0.980804 / 0.979210 / 0.980938 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_2048_b64 | 1.069827 / 1.049082 / 1.071578 | 1.044800 / 1.024540 / 1.046509 | 1.041035 / 1.020852 / 1.042753 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_2048_b128 | 1.069827 / 1.049082 / 1.071578 | 1.044800 / 1.024540 / 1.046509 | 1.041035 / 1.020852 / 1.042753 |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin_cost | decode_2048_b256 | 1.069827 / 1.049082 / 1.071578 | 1.044800 / 1.024540 / 1.046509 | 1.041035 / 1.020852 / 1.042753 |

## Predeclared claim gates

| Comparison | Reserved C4 limit confirmed | All reported PPL points within limits | All task noninferiority checks pass | CC C4 superiority confirmed | Joint positive workload cases |
|---|---|---|---|---|---|
| opt125m_cc_vs_heads_ffn_r08250 | True | False | False | True | None |
| opt350m_cc_vs_heads_ffn_r08750 | True | True | False | False | None |
| opt125m_cc_vs_heads_ffn_r08500_quality_margin | True | True | True | False | None |
| opt350m_cc_vs_heads_ffn_r09000_quality_margin | True | True | False | False | None |

A failed task noninferiority check narrows PPL-based claims. A cost failure is specific to the tested endpoint and execution contract; it is not evidence that every possible CC architecture fails.

## Observed construction resources

Wall times are resource observations on the local laptop, not controlled cross-machine speed benchmarks. Moments/grouping and candidate scoring are shared by the declared endpoint family; do not assign their whole cost independently to every method or present joint candidate scoring as isolated algorithm timing.

| Model | Seed | Moments + RIA grouping (s) | Joint candidate scoring (s) | Peak allocated MiB: moments / scores |
|---|---:|---:|---:|---|
| opt-125m | 5 | 460.749 | 220.877 | 709.5 / 821.6 |
| opt-125m | 6 | 483.021 | 213.672 | 709.5 / 821.6 |
| opt-125m | 7 | 487.922 | 203.879 | 709.5 / 821.6 |
| opt-350m | 5 | 1784.288 | 998.397 | 1261.7 / 1693.0 |
| opt-350m | 6 | 1771.221 | 889.162 | 1261.7 / 1693.0 |
| opt-350m | 7 | 1661.988 | 897.769 | 1261.7 / 1693.0 |

| Endpoint | Constructor including save/checkpoint work (s) | Peak allocated MiB |
|---|---:|---:|
| opt-125m / cc_batch_obs / 0.82 / seed 5 | 53.602 | 1041.7 |
| opt-125m / cc_batch_obs / 0.82 / seed 6 | 49.792 | 1041.7 |
| opt-125m / cc_batch_obs / 0.82 / seed 7 | 52.835 | 1041.7 |
| opt-125m / heads_ffn / 0.825 / seed 5 | 5.706 | 388.1 |
| opt-125m / heads_ffn / 0.825 / seed 6 | 3.171 | 405.6 |
| opt-125m / heads_ffn / 0.825 / seed 7 | 5.018 | 392.4 |
| opt-350m / cc_batch_obs / 0.875 / seed 5 | 170.199 | 2039.1 |
| opt-350m / cc_batch_obs / 0.875 / seed 6 | 161.341 | 2039.1 |
| opt-350m / cc_batch_obs / 0.875 / seed 7 | 159.738 | 2039.1 |
| opt-350m / heads_ffn / 0.875 / seed 5 | 17.743 | 903.5 |
| opt-350m / heads_ffn / 0.875 / seed 6 | 9.558 | 876.1 |
| opt-350m / heads_ffn / 0.875 / seed 7 | 12.547 | 848.8 |
| opt-125m / heads_ffn / 0.85 / seed 5 | 4.966 | 396.4 |
| opt-125m / heads_ffn / 0.85 / seed 6 | 2.607 | 416.3 |
| opt-125m / heads_ffn / 0.85 / seed 7 | 3.980 | 396.2 |
| opt-350m / heads_ffn / 0.9 / seed 5 | 15.759 | 928.5 |
| opt-350m / heads_ffn / 0.9 / seed 6 | 9.090 | 888.3 |
| opt-350m / heads_ffn / 0.9 / seed 7 | 12.571 | 896.3 |

## Provenance and scope

[Frozen selection](main_development_selection.json), [main launch](main_confirmation_launch.json), [complete numerical audit](results/main_confirmation_analysis.json), [decision protocol](FINAL_CONFIRMATION_DECISION_PROTOCOL.md), and [precise area definition](PHYSICAL_AREA_DEFINITION.md). Raw failures and development attempts remain preserved. No whole-chip acceleration, broad Transformer/CNN ranking, or algorithmic firstness is inferred.
