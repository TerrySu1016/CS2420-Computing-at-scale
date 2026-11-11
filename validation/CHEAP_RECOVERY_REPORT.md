# Cheap selection followed by fixed 1M recovery

One new initialization/recovery pipeline completed. Practical promotion: **False**.

This tests whether the cheaper OBS-parallel initializer carries its gain into the exact earlier recovery schedule. The source, parent and comparator records were frozen before the new endpoint. No teacher-block affine refit was applied.

| Method | WT development PPL | C4 development PPL | Status |
|---|---:|---:|---|
| New parent, before recovery | 34.31876 | 26.16196 | Restored and checked |
| New parent, after 1M recovery | 33.32470 | 25.35407 | New fixed endpoint |
| old_cc, after identical 1M schedule | 33.96640 | 25.83571 | Explicit historical control |
| graph_fine, after identical 1M schedule | 35.19775 | 27.01128 | Explicit historical control |
| graph_kl, after identical 1M schedule | 34.32235 | 27.03018 | Explicit historical control |
| Dense | 28.80283 | 23.26959 | Historical reference |

## Frozen decision criteria

Promotion requires at least 2% geometric-mean PPL improvement over the original recovered CC recipe, improvement on both datasets, superiority to both stronger channel controls on both datasets, and the unchanged +10% dense quality gate on both datasets.

- Improvement over the original recovered CC recipe: 1.8767% geometric-mean PPL; both datasets improve: True.
- Both stronger channel controls beaten on both datasets: True.
- New endpoint / dense: WT 1.156994, C4 1.089580; both +10% gates pass: False.

Passing some criteria does not waive the remaining ones. These are development observations from one fixed pipeline, not an independent confirmation or a claim about unseen calibration seeds.

## Fairness, cost and integrity

The new run used exactly 1,048,576 input tokens, 1,046,528 next-token targets and 256 successful optimizer updates, with zero skipped updates. The training loop AST matches all three historical comparators. The data hash, order, learning rate, warmup, dropout seed, clipping and mixed-precision settings match. This matches data and updates, not training FLOPs.

Only retained decoder linear weights changed. Biases, normalization, embeddings and head were frozen; runtime digests and the saved endpoint verify the frozen parameters and zero masked coefficients. Initial PPL agrees with the recorded parent within 2e-6 in log ratio.

Training took 402.03 seconds with peak PyTorch allocation 2077.0 MiB on the local 6 GB GPU. This is a single observed wall time, not a repeated timing benchmark. Parent construction was an earlier 71.86-second stage from cached moments/groups. No rental was used.

The CC endpoint has 6,246 full static-linear tiles; the conditional 1.02105924 macro-area charge gives approximately 6,377.54. Each stronger channel baseline uses 6,366 tiles. The small residual budget mismatch is explicit. These costs include the vocabulary matrix but are not measured latency, energy or full-array execution.

This is a composition of established selection and fixed-mask recovery techniques. A successful score alone would not establish algorithmic novelty. Longer or more diverse recovery, another seed and a second model were not tested in this fixed 1M experiment.

[Predeclared protocol](./CHEAP_RECOVERY_COMPOSITION_PROTOCOL.md) | [Frozen launch and historical controls](./cheap_recovery_launch.json) | [Raw new result](./results/cheap_recovery.jsonl) | [Audited comparisons](./results/cheap_recovery_summary.json)
