# Team LC branch: replication and hardware-format audit

Source commit: `ab9e53acb92c9a2ee0cc478dafa9692283e51853`. Status: **completed**; 34/34 fits and 68 full quality readouts.

At 75% retention, 9/9 completed model/seed endpoints pass both predeclared +10% gates. The largest observed PPL increase on either corpus among those endpoints is 4.015%, providing margin below the predeclared threshold.

## Main results at 75% decoder-block tile retention

| Model | Seeds | Dense WT / C4 | CC WT / C4 | Imported LC WT / C4 | Both +10% gates |
|---|---:|---:|---:|---:|---:|
| OPT-125m | 3 | 28.803 / 23.270 | 35.700 / 27.004 | 29.270 / 23.837 | 3/3 |
| OPT-350m | 3 | 22.788 / 19.652 | 30.190 / 23.969 | 23.625 / 20.274 | 3/3 |
| OPT-1.3b | 3 | 15.126 / 14.159 | 17.295 / 15.919 | 15.017 / 14.378 | 3/3 |

## What was imported and what changed

All 15 files from the new commit were preserved byte-for-byte. Eight shared helper/evaluation files also match upstream exactly. The branches have no Git merge base, so the new files were imported without rebasing or replacing the current research checkout.

The imported algorithm chooses directions using diagonal activation energy, searches normalized k in [0.1,10], converts it to physical c, then jointly fits all constraints in FP64. The manuscript calls it activation-normalized LC. The earlier reference uses an inverse-metric score, physical c in [0.25,4], FP32 fits and a calibration fallback. They share the four-stream representation but are distinct algorithms. Their results remain separately labeled.

The new harness calls the imported optimizer unchanged. Its first evaluation matches the original independently rounded effective-weight representation; its second executes the physical FP16 coefficient/scale/pre-add format. It reuses verified calibration moments, groups and budgets. Each comparator is checked for equal token hashes, preparation and allocation; mask hashes are also checked when available.

The upstream `edge_multiply_adds_per_token = 2 * pairs` field describes two affine expressions and is not an adequate scalar-operation cost for our implemented frontend. The corrected derived accounting records one shared FP16 multiply and two FP16 add/subtract operations per combined pair/token (three scalar operations), plus FP16 scales and two-bit cell selectors. The archived upstream code remains unchanged; hardware claims use these explicit counts and the actual implemented netlist.

The maximum absolute PPL change between expanded-weight and packed FP16 execution across completed settings is 0.009666%. This comparison directly tests the representation gap; it is not a claim of measured silicon accuracy.

## Every completed configuration

| Model | Retention | Seed | Search | Packed WT | Packed C4 | Expanded WT | Expanded C4 | Gate |
|---|---:|---:|---|---:|---:|---:|---:|---|
| 1.3b | 75% | 0 | grid 41 | 15.1298 | 14.3704 | 15.1299 | 14.3698 | pass |
| 1.3b | 75% | 1 | grid 41 | 14.9357 | 14.3848 | 14.9358 | 14.3842 | pass |
| 1.3b | 75% | 2 | grid 41 | 14.9863 | 14.3783 | 14.9877 | 14.3783 | pass |
| 1.3b | 87.5% | 0 | grid 41 | 14.8284 | 14.2267 | 14.8290 | 14.2270 | pass |
| 1.3b | 87.5% | 1 | grid 41 | 14.6702 | 14.2507 | 14.6694 | 14.2514 | pass |
| 1.3b | 87.5% | 2 | grid 41 | 14.7016 | 14.2432 | 14.7019 | 14.2436 | pass |
| 1.3b | 90% | 0 | grid 41 | 14.7808 | 14.2008 | 14.7816 | 14.2006 | pass |
| 1.3b | 90% | 1 | grid 41 | 14.6358 | 14.2204 | 14.6351 | 14.2202 | pass |
| 1.3b | 90% | 2 | grid 41 | 14.7033 | 14.2131 | 14.7032 | 14.2134 | pass |
| 125m | 75% | 0 | alternate 41 | 29.2520 | 23.8372 | 29.2521 | 23.8371 | pass |
| 125m | 75% | 0 | grid 11 | 29.3394 | 23.8467 | 29.3395 | 23.8466 | pass |
| 125m | 75% | 0 | grid 21 | 29.0744 | 23.8358 | 29.0748 | 23.8356 | pass |
| 125m | 75% | 0 | grid 41 | 29.2263 | 23.8309 | 29.2260 | 23.8308 | pass |
| 125m | 75% | 0 | grid 81 | 29.1904 | 23.8340 | 29.1902 | 23.8339 | pass |
| 125m | 75% | 0 | refine 41 | 29.2185 | 23.8363 | 29.2181 | 23.8367 | pass |
| 125m | 75% | 1 | grid 41 | 28.9839 | 23.8524 | 28.9838 | 23.8525 | pass |
| 125m | 75% | 2 | grid 41 | 29.6012 | 23.8264 | 29.6009 | 23.8264 | pass |
| 125m | 85% | 0 | grid 41 | 28.3045 | 23.5064 | 28.3049 | 23.5063 | pass |
| 125m | 87.5% | 0 | grid 41 | 28.1960 | 23.4320 | 28.1963 | 23.4319 | pass |
| 125m | 87.5% | 1 | grid 41 | 28.2616 | 23.4681 | 28.2615 | 23.4681 | pass |
| 125m | 87.5% | 2 | grid 41 | 28.4990 | 23.4510 | 28.4990 | 23.4512 | pass |
| 125m | 80% | 0 | grid 41 | 28.6961 | 23.6593 | 28.6960 | 23.6589 | pass |
| 125m | 95% | 0 | grid 41 | 28.0308 | 23.3026 | 28.0309 | 23.3024 | pass |
| 125m | 90% | 0 | grid 41 | 28.1061 | 23.3777 | 28.1069 | 23.3779 | pass |
| 350m | 75% | 0 | grid 41 | 23.6395 | 20.2668 | 23.6389 | 20.2669 | pass |
| 350m | 75% | 1 | grid 41 | 23.7033 | 20.2989 | 23.7035 | 20.2986 | pass |
| 350m | 75% | 2 | grid 41 | 23.5337 | 20.2566 | 23.5339 | 20.2571 | pass |
| 350m | 85% | 0 | grid 41 | 23.1901 | 19.9730 | 23.1896 | 19.9730 | pass |
| 350m | 87.5% | 0 | grid 41 | 23.1354 | 19.8937 | 23.1352 | 19.8937 | pass |
| 350m | 87.5% | 1 | grid 41 | 23.0734 | 19.9253 | 23.0734 | 19.9254 | pass |
| 350m | 87.5% | 2 | grid 41 | 23.0192 | 19.9176 | 23.0195 | 19.9174 | pass |
| 350m | 80% | 0 | grid 41 | 23.3165 | 20.1214 | 23.3161 | 20.1215 | pass |
| 350m | 95% | 0 | grid 41 | 22.8396 | 19.7442 | 22.8393 | 19.7436 | pass |
| 350m | 90% | 0 | grid 41 | 23.0199 | 19.8414 | 23.0200 | 19.8411 | pass |

## Full zero-shot task evaluations

| Model | PIQA accuracy | ARC-Easy normalized accuracy |
|---|---:|---:|
| OPT-125m | 62.677% | 39.773% |
| OPT-350m | 64.853% | 40.530% |

These use seed 0 at 75%, all 1,838 PIQA and 2,376 ARC-Easy items. Exact item/prompt/target identities match the previous controls.

| Model | Task | Reference | Difference (pp) | Paired 95% interval (pp) |
|---|---|---|---:|---|
| 125m | piqa | dense | -0.218 | [-1.034, +0.598] |
| 125m | piqa | cc | +0.326 | [-0.762, +1.469] |
| 125m | arc_easy | dense | -0.168 | [-1.010, +0.631] |
| 125m | arc_easy | cc | +1.221 | [+0.168, +2.273] |
| 350m | piqa | dense | +0.326 | [-0.544, +1.251] |
| 350m | piqa | cc | +2.013 | [+0.707, +3.373] |
| 350m | arc_easy | dense | +0.168 | [-0.715, +1.052] |
| 350m | arc_easy | cc | +2.483 | [+1.221, +3.746] |

These are secondary single-seed development measurements. An interval including zero is not evidence of equivalence. [Raw task scores and paired comparisons](downstream/summary.json).

## Imported operands in the systolic array

All 56,784 checked FP32 outputs passed at RTL and again through the unchanged placed/global-route-optimized netlist. The 48 paired cases use six real layer patches, two calibration seeds, actual dense-model held-out C4 inputs, four token counts and two injection intervals.

For the 128-token, sufficient-bandwidth case, imported variable-scale LC takes 438 array-run cycles versus 568 for dense (1.297x; 22.89% fewer cycles). Reusing the unchanged physical compute-macro area ratio 1.2754x gives 1.65% lower area-time product in this case.

These are array-compute results and global-route physical estimates, with ideal clocks and zero-delay netlist replay. They exclude external memory and full-model latency. The earlier matched-bandwidth sweep and fixed-scale alternative remain separately labeled.

[RTL receipt](array/result.json) | [Post-physical receipt](array/postphysical.json) | [Exact workload vectors and cases](array/manifest.json)

## Interpretation and scope

5000 paired resamples; circular four-window WT blocks and C4 documents. Conditional on calibration seed; development data; no multiplicity correction.

Three model sizes and three calibration seeds test robustness. These runs do not establish a monotonically improving scaling trend, Transformer-versus-CNN superiority, or novelty of least squares. The experiment establishes the imported algorithm and its physically encoded inference behavior under a matched one-shot protocol.

Hardware cost must use the existing variable-c LC architecture, including its multiplier and four-way selector. Fixed-c=1 area savings cannot be assigned to this branch. GPU evaluation time measures software overhead, not systolic-array speed. See the linked hardware report for bandwidth and physical-estimation assumptions.

## Reproduction and evidence

- [Frozen supplemental protocol](../../lc_branch_20261201/PROTOCOL.md)
- [Upstream source receipt](../../lc_branch_20261201/upstream.json)
- [Shared-dependency audit](../../lc_branch_20261201/dependency_audit.json)
- [CSV endpoint table](endpoints.csv)
- [Raw replay summary and paired intervals](summary.json)
- [Prior hardware report](../lc_20261201/HARDWARE_REPORT.md)
- [Imported core algorithm](../../../ccpack/lc.py)
