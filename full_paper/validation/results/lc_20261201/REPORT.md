# Linear-combination column combining: experiment report

## Main findings

LC retains more of a pretrained OPT model's quality by giving each packed coefficient four input directions instead of two. The fixed c=1 form retains the useful mixed directions while removing the shared multiplier. All fits use calibration data and closed-form reconstruction, with zero gradient updates.

**Recommended next prototype:** fixed-c=1 LC at 75% decoder-block tile retention, with the shared RIA-style pairs, integer CC allocation and joint LS used here. This is a development-data recommendation: retain the learned-c results as the stronger reconstruction reference and require the measured original-input bandwidth before predicting an array speedup. The recommendation follows the completed quality and cost comparison; it does not replace the predeclared learned-c main experiment.

The following PPL values are means over calibration seeds 0, 1 and 2 at **75% decoder-block tile retention**. Each cell lists WikiText-2 / C4 PPL; lower is better. Dense is the corresponding uncompressed model.

| Model | Dense | Ordinary CC + LS | LC, learned shared c | LC, c=1 | LC dual gates |
|---|---:|---:|---:|---:|---:|
| OPT-125M | 28.803 / 23.270 | 35.700 / 27.004 | 29.381 / 23.813 | 29.113 / 23.926 | 3/3 |
| OPT-350M | 22.788 / 19.652 | 30.190 / 23.969 | 23.570 / 20.225 | 23.581 / 20.261 | 3/3 |
| OPT-1.3B | 15.126 / 14.159 | 17.295 / 15.919 | 15.115 / 14.361 | 15.015 / 14.408 | 3/3 |

These methods share calibration examples, groups, selected pairs, layer allocation, coefficient-slot counts and joint compensation. The stronger CC-axis ablation also matches LC's direction-selection score. On 125M and 350M it fails the dual gate at this budget while LC passes all seeds; its 1.3B seed-0 endpoint passes, so the larger-model LC result is a better quality margin rather than a uniquely passing format. See [the complete matched control](AXIS_CONTROL.md).

**Downstream evidence:** OPT-350M, seed 0, c=1 retains 64.527% PIQA accuracy and 40.362% ARC-Easy normalized accuracy, matching the dense aggregate scores. Compared with ordinary CC, improvements are +1.687 percentage points [0.381, 2.992] and +2.315 points [1.052, 3.577] in descriptive paired 95% intervals. Predictions differ from dense despite equal totals. This is one calibration seed on two tasks, not an equivalence test. See [the task report](downstream/REPORT.md).

**Systolic evidence:** the connected 4x12 FP16/FP32 macro passes an independent integer floating-point oracle at RTL, mapped and post-physical-netlist stages. At 128 tokens and a common cap of 24 original activation words/clock, c=1 takes 435 cycles versus 568 for dense: 23.42% fewer cycles, or 1.306x speedup. Combining the same macro's global-route cell area and common-clock cycle count gives 9.37% lower compute area-time. At 12 words/clock the cycle comparison is 562 versus 568, and area-time is worse than dense. See [the full hardware report](HARDWARE_REPORT.md).

**What the work reduction means:** at this budget, whole-linear tile work falls by 17.18% on OPT-125M, 22.96% on OPT-350M, 23.04% on OPT-1.3B. The unchanged vocabulary head and embedding projections are included. These counts are distinct from a full-model wall-time measurement.

**Scope and contribution:** this is an implemented one-shot CC format, a controlled study of its reconstruction benefit, and a validated hardware feasibility/cost result. Least squares, vector directions and shared arithmetic are established components. The completed protocol covers one Transformer family at three sizes; it does not establish Transformer-versus-CNN superiority, silicon energy, or a measured end-to-end GPU/accelerator speedup. The reused evaluation pools are development evidence.

**Reproduction:** [protocol](../../lc_20261201/PROTOCOL.md), [reproduction guide](../../../paper/lc_20261201/REPRODUCE.md), [completion audit](completion.json), [encoded-payload backup index](payload_index.json), and [paper PDF](../../../output/pdf/OneShot_LC_Transformer_Paper_2026-12-01.pdf).

## Detailed measurements

This snapshot contains only completed, replayed measurements. It is development evidence, with no recovery training.

Completed quality rows (including historical controls): 93; matched LC/CC pairs: 42.

| Model | Block tiles retained | Seed | Method | WT PPL | C4 PPL | Both +10% gates |
|---|---:|---:|---|---:|---:|---|
| OPT-1.3b | 75% | 0 | CC | 17.0052 | 15.8315 | fail |
| OPT-1.3b | 75% | 1 | CC | 17.1151 | 15.9853 | fail |
| OPT-1.3b | 75% | 2 | CC | 17.7637 | 15.9406 | fail |
| OPT-1.3b | 87.5% | 0 | CC | 15.3010 | 14.8202 | pass |
| OPT-1.3b | 87.5% | 1 | CC | 15.4247 | 14.9505 | pass |
| OPT-1.3b | 87.5% | 2 | CC | 16.0760 | 14.9421 | pass |
| OPT-1.3b | 75% | 0 | CC_AXIS | 16.5171 | 15.5055 | pass |
| OPT-1.3b | 100% | 0 | DENSE | 15.1263 | 14.1590 | pass |
| OPT-1.3b | 75% | 0 | LC | 15.2492 | 14.3620 | pass |
| OPT-1.3b | 75% | 1 | LC | 14.9452 | 14.3625 | pass |
| OPT-1.3b | 75% | 2 | LC | 15.1514 | 14.3597 | pass |
| OPT-1.3b | 87.5% | 0 | LC | 14.9873 | 14.2204 | pass |
| OPT-1.3b | 87.5% | 1 | LC | 14.7246 | 14.2336 | pass |
| OPT-1.3b | 87.5% | 2 | LC | 14.8162 | 14.2336 | pass |
| OPT-1.3b | 90% | 0 | LC | 14.9319 | 14.1958 | pass |
| OPT-1.3b | 90% | 1 | LC | 14.6803 | 14.2083 | pass |
| OPT-1.3b | 90% | 2 | LC | 14.8319 | 14.2035 | pass |
| OPT-125m | 75% | 0 | CC | 35.6525 | 27.0025 | fail |
| OPT-125m | 75% | 1 | CC | 35.6952 | 27.1058 | fail |
| OPT-125m | 75% | 2 | CC | 35.7535 | 26.9023 | fail |
| OPT-125m | 87.5% | 0 | CC | 29.9779 | 24.4822 | pass |
| OPT-125m | 87.5% | 1 | CC | 29.9897 | 24.6390 | pass |
| OPT-125m | 87.5% | 2 | CC | 30.7091 | 24.6222 | pass |
| OPT-125m | 75% | 0 | CC_AXIS | 34.6569 | 26.3175 | fail |
| OPT-125m | 75% | 1 | CC_AXIS | 34.4626 | 26.3930 | fail |
| OPT-125m | 75% | 2 | CC_AXIS | 34.3640 | 26.3968 | fail |
| OPT-125m | 100% | 0 | DENSE | 28.8028 | 23.2696 | pass |
| OPT-125m | 75% | 0 | LC | 29.4311 | 23.8067 | pass |
| OPT-125m | 75% | 1 | LC | 29.1648 | 23.8038 | pass |
| OPT-125m | 75% | 2 | LC | 29.5470 | 23.8270 | pass |
| OPT-125m | 80% | 0 | LC | 29.0227 | 23.6409 | pass |
| OPT-125m | 85% | 0 | LC | 28.6960 | 23.4907 | pass |
| OPT-125m | 87.5% | 0 | LC | 28.5834 | 23.4176 | pass |
| OPT-125m | 87.5% | 1 | LC | 28.4938 | 23.4407 | pass |
| OPT-125m | 87.5% | 2 | LC | 28.6002 | 23.4315 | pass |
| OPT-125m | 90% | 0 | LC | 28.4932 | 23.3699 | pass |
| OPT-125m | 95% | 0 | LC | 28.4399 | 23.3007 | pass |
| OPT-350m | 75% | 0 | CC | 29.7313 | 23.9180 | fail |
| OPT-350m | 75% | 1 | CC | 29.6641 | 23.9529 | fail |
| OPT-350m | 75% | 2 | CC | 31.1759 | 24.0357 | fail |
| OPT-350m | 87.5% | 0 | CC | 24.7232 | 21.2037 | pass |
| OPT-350m | 87.5% | 1 | CC | 24.9572 | 21.3008 | pass |
| OPT-350m | 87.5% | 2 | CC | 25.5622 | 21.3210 | fail |
| OPT-350m | 75% | 0 | CC_AXIS | 28.5192 | 23.2642 | fail |
| OPT-350m | 75% | 1 | CC_AXIS | 28.2459 | 23.3055 | fail |
| OPT-350m | 75% | 2 | CC_AXIS | 28.8958 | 23.3718 | fail |
| OPT-350m | 100% | 0 | DENSE | 22.7882 | 19.6520 | pass |
| OPT-350m | 75% | 0 | LC | 23.5142 | 20.2287 | pass |
| OPT-350m | 75% | 1 | LC | 23.6644 | 20.2417 | pass |
| OPT-350m | 75% | 2 | LC | 23.5300 | 20.2038 | pass |
| OPT-350m | 80% | 0 | LC | 23.2993 | 20.0804 | pass |
| OPT-350m | 85% | 0 | LC | 23.1617 | 19.9545 | pass |
| OPT-350m | 87.5% | 0 | LC | 23.0706 | 19.8824 | pass |
| OPT-350m | 87.5% | 1 | LC | 23.1140 | 19.8979 | pass |
| OPT-350m | 87.5% | 2 | LC | 22.9886 | 19.8794 | pass |
| OPT-350m | 90% | 0 | LC | 22.9147 | 19.8289 | pass |
| OPT-350m | 95% | 0 | LC | 22.8379 | 19.7432 | pass |

## Method and reproducibility

LC uses a shared slope per input pair, four row-specific input choices, and joint constrained anchored LS. CC receives exactly the same pairs, selected pair subset, integer allocation and calibration examples. The primary LC evaluator explicitly rounds the shared scale and pre-adds to FP16.

Paired circular 4-window block bootstrap for WikiText; paired document bootstrap for C4, 5000 resamples, seed 24201201. Intervals conditional on each calibration seed; no multiple-testing correction.

Three historical calibration seeds and the reused held-out pools are development measurements. They are not independent confirmation of a newly chosen method. A shared calibration-objective fallback does not guarantee held-out improvement.

The 75% budget refers to decoder-block 128x128 tiles. The unchanged vocabulary head and embedding projections reduce whole-linear savings. It is not a 25% total-model latency reduction.

## Files

- [Frozen protocol](../../lc_20261201/PROTOCOL.md)
- [Machine-readable summary and paired intervals](summary.json)
- [Endpoint table](endpoints.csv)
- [New LC method](../../../ccpack/linear_combination.py)

Per-run JSON contains source identities, token hashes, raw window losses, layer diagnostics, and hashes for the physically encoded endpoints. Original papers and reports remain unchanged.

## Fixed-scale hardware ablation

These runs use c=1, so the shared input multiplier and slope search disappear. They remain a follow-up development ablation, not a replacement of the prespecified main method.

| Model | c | Seeds completed | Mean WT PPL | Mean C4 PPL | Both gates |
|---|---|---:|---:|---:|---:|
| OPT-125m | shared learned | 3 | 29.3810 | 23.8125 | 3/3 |
| OPT-125m | 1 | 3 | 29.1130 | 23.9260 | 3/3 |
| OPT-350m | shared learned | 3 | 23.5696 | 20.2247 | 3/3 |
| OPT-350m | 1 | 3 | 23.5808 | 20.2607 | 3/3 |
| OPT-1.3b | shared learned | 3 | 15.1153 | 14.3614 | 3/3 |
| OPT-1.3b | 1 | 3 | 15.0150 | 14.4085 | 3/3 |

## Quality-matched work opportunity

For each calibration seed, select the lowest-work *observed* ordinary-CC and LC endpoint satisfying both +10% gates. Cloud-model comparisons require identical parsed preparation manifests; historical controls on other moments are excluded. This is a development-set operating-point comparison; no unmeasured budget is interpolated, and the CC-axis control is only evaluated at 75%. The following ratios assume time proportional to whole-linear tile work and do not include LC overhead or memory stalls.

| Model | Seed | CC block retention | LC block retention | Conditional work ratio CC/LC | Area-overhead break-even |
|---|---:|---:|---:|---:|---:|
| OPT-125m | 0 | 85% | 75% | 1.0826 | 8.26% |
| OPT-125m | 1 | 85% | 75% | 1.0826 | 8.26% |
| OPT-125m | 2 | 85% | 75% | 1.0826 | 8.26% |
| OPT-350m | 0 | 87.5% | 75% | 1.1490 | 14.90% |
| OPT-350m | 1 | 87.5% | 75% | 1.1490 | 14.90% |
| OPT-350m | 2 | 90% | 75% | 1.1780 | 17.80% |
| OPT-1.3b | 0 | 87.5% | 75% | 1.1496 | 14.96% |
| OPT-1.3b | 1 | 87.5% | 75% | 1.1496 | 14.96% |
| OPT-1.3b | 2 | 87.5% | 75% | 1.1496 | 14.96% |

## Hardware validation

Connected 4x12 FP16/FP32 systolic RTL: all three formats passed; 81,120 valid partial-sum outputs were checked against the independent integer oracle. Six endpoint patches, four token counts and two issue intervals were replayed per format.

Frontend RTL and mapped-netlist replay: 884,736 outputs per stage across 16/128 receivers and three formats. Nangate45/OpenROAD uses a common 10 ns target with ideal clocks and global-route parasitics.

| Tokens | Dense run cycles | LC shared-c run cycles | LC c=1 run cycles |
|---:|---:|---:|---:|
| 1 | 60 | 57 | 54 |
| 8 | 88 | 78 | 75 |
| 32 | 184 | 150 | 147 |
| 128 | 568 | 438 | 435 |

The table uses issue interval 1 and includes LC precomputation. Full trace counters also include reset and weight/selector installation; both issue intervals are recorded in [array_cycles.csv](array_cycles.csv). At 128 tokens, the full local trace is 588 clocks for dense and 450 for fixed-c LC (1.307x). External memory timing is not part of this RTL trace. All formats consume the same original activation inputs.

Integrated macro physical flow status: **completed**. No unfinished physical result is treated as a measured net speedup.

- [Fixed-scale and matched-quality source records](supplement.json)
- [Frontend raw implementation results](hardware_final/summary.json)
- [Connected-array functional result](array/result.json)
- [Connected-array workloads and counters](array/manifest.json)
- [Integrated physical implementation](array_physical/result.json)
