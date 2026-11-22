# GCP A100 grouping screen: completed development evidence

The campaign tests four new grouping endpoints on two model families. It does not repeat
the four full-endpoint methods submitted to Harvard. Small runtime smokes are excluded.

Frozen promotion gate passed: **False**. Eligible candidates: none.

No novel method, independent confirmation, equal-area win or GPU speedup is established.
The original one-shot column-combining research question remains open; a failed score/grouping
candidate does not establish that every packing method is a dead end.

![Paired development quality results](./quality.png)

Error bars are descriptive paired bootstrap intervals for change from dense,
not corrected confirmatory claims. All methods and both datasets are shown.

## Matched quality results

All methods retain three weights per four-input group in every FFN output projection.
They use one LS fit, zero gradient updates, the same dense calibration covariances,
the same singleton-OBS support selection and identical evaluation tokens. A negative
PPL change is a development-set improvement, not a proven generalization gain.

| Model | Method | WikiText PPL | Change | C4 development PPL | Change |
|---|---|---:|---:|---:|---:|
| opt-125m | Dense | 28.802853 | — | 25.988458 | — |
| opt-125m | Wanda assignment + LS (control) | 28.118944 | -2.374% | 26.105917 | +0.452% |
| opt-125m | RIA assignment + LS (control) | 28.326188 | -1.655% | 26.106423 | +0.454% |
| opt-125m | OBS assignment + LS (candidate) | 28.230369 | -1.988% | 26.106237 | +0.453% |
| opt-125m | OBS, 128-input bands + LS (candidate) | 28.164578 | -2.216% | 26.130514 | +0.547% |
| Qwen2.5-0.5B | Dense | 13.631346 | — | 19.092469 | — |
| Qwen2.5-0.5B | Wanda assignment + LS (control) | 14.019514 | +2.848% | 19.509513 | +2.184% |
| Qwen2.5-0.5B | RIA assignment + LS (control) | 13.973025 | +2.507% | 19.485385 | +2.058% |
| Qwen2.5-0.5B | OBS assignment + LS (candidate) | 14.070011 | +3.218% | 19.542238 | +2.356% |
| Qwen2.5-0.5B | OBS, 128-input bands + LS (candidate) | 14.156152 | +3.850% | 19.558668 | +2.442% |

## Calibration diagnostic

Geometric mean of per-layer calibration NMSE ratios to the Wanda assignment control.
A ratio below one indicates better local reconstruction; it does not establish better PPL.

| Model | Method | Calibration NMSE ratio |
|---|---|---:|
| facebook/opt-125m | RIA assignment + LS (control) | 1.024487 |
| facebook/opt-125m | OBS assignment + LS (candidate) | 0.919728 |
| facebook/opt-125m | OBS, 128-input bands + LS (candidate) | 1.001641 |
| Qwen/Qwen2.5-0.5B | RIA assignment + LS (control) | 1.006676 |
| Qwen/Qwen2.5-0.5B | OBS assignment + LS (candidate) | 0.986770 |
| Qwen/Qwen2.5-0.5B | OBS, 128-input bands + LS (candidate) | 1.066115 |

## What this does and does not show

The two candidates must beat **both** optimized controls by at least 0.002 nats/token,
have an upper paired descriptive bootstrap difference below zero, and remain within
+10% dense PPL on both datasets in both models. All comparisons, including failures,
are retained in [the exact gate](./promotion.json) and [summary](./summary.json).

The data are the existing development pools, not untouched confirmation. One calibration
seed is insufficient for a paper main result. Raw PPL across OPT and Qwen is not a
model-size trend: tokenizer, model family and training all differ.

Original input-index spans are only locality proxies. A freely permuted FFN producer
can change their physical meaning; no wirelength or hardware benefit follows directly.

## Resource observations

| Model | Full four-method batch (s) | Peak allocated GPU MiB | Static linear MAC saving, including head |
|---|---:|---:|---:|
| facebook/opt-125m | 83.9 | 1278.6 | 5.729% |
| Qwen/Qwen2.5-0.5B | 364.0 | 4228.0 | 5.294% |

These times include preparation within each model process and dense/compressed
reference evaluation. Static MAC reduction is not measured latency, energy or area.
Setup, downloads, smokes, tests and backups also consume VM time.

## Reproduction and remaining work

- [Frozen protocol](../../cluster_scale/GCP_GROUPING_PROTOCOL.md).
- [OPT record](./full-0.json), [Qwen record](./full-4.json), [campaign ledger](./campaign.json).
- The private research bucket retains immutable source/data releases and all endpoint weights/masks.
- Exact source file and token hashes are embedded in each model record.
- Compare Harvard channel/pair/chain/contiguous endpoints when available under the matched protocol.
- Before a paper main claim: strong cost-matched controls, physical cost evidence, multiple seeds,
  within-family model-size comparisons, fresh confirmation and downstream tasks.
