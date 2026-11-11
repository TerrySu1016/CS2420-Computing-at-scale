# Selection occupancy explains a quality/service tradeoff

All 252 reconstructed masks match the previously recorded GPU mask hashes.
This audit generates no new quality measurements: it joins actual selected
input identities to the completed direction-A development screen. The original
350M checkpoint-prefix failure and the successful extension remain available.

| Model | k | Row clustering | Inputs per original pair | FC2 input / dense | WT PPL | C4 PPL |
|---|---:|---|---:|---:|---:|---:|
| opt125 | 1 | False | 1.83050 | 0.93644 | 29.97810 | 24.48210 |
| opt125 | 4 | False | 1.67056 | 0.87646 | 34.38266 | 26.73272 |
| opt125 | 8 | False | 1.45851 | 0.79694 | 36.13663 | 27.73398 |
| opt125 | 8 | True | 1.46281 | 0.79855 | 35.78736 | 27.64165 |
| opt125 | 16 | False | 1.26184 | 0.72319 | 37.29001 | 28.38268 |
| opt125 | 16 | True | 1.26460 | 0.72423 | 37.30068 | 28.33428 |
| opt125 | 32 | False | 1.12489 | 0.67183 | 38.15137 | 28.80503 |
| opt350 | 1 | False | 1.99963 | 0.99989 | 24.03739 | 20.82699 |
| opt350 | 4 | False | 1.93411 | 0.98010 | 27.43316 | 22.53522 |
| opt350 | 8 | False | 1.77074 | 0.93074 | 28.75644 | 23.29066 |
| opt350 | 8 | True | 1.77403 | 0.93174 | 28.53714 | 23.18896 |
| opt350 | 16 | False | 1.52219 | 0.85566 | 29.65332 | 23.83126 |
| opt350 | 16 | True | 1.52641 | 0.85694 | 29.28222 | 23.74477 |
| opt350 | 32 | False | 1.27908 | 0.78222 | 30.17614 | 24.17164 |

## What the counts establish

For OPT-350M at k=1, almost every original pair requires both input candidates
across a 128-row tile. Its FC2 input service is therefore almost unchanged
despite the reduced number of stored weight columns. The 125M model contains
more globally redundant FFN producers, and the audit includes their exact
elimination. It would be incorrect to claim no input reduction on every model.

Increasing shared selection reduces actual input service, including global
producer elimination, but the already measured quality becomes worse. Row
clustering has limited quality benefit in these cases and does not restore the
original k=1 result. This supports a tradeoff in these fixed masks and budgets;
it does not establish an optimal frontier or rule out other grouping methods.

The mean uses **original pairs**. A pair whose unused candidate is globally
eliminated still counts as a one-input pair in each row tile. Counting only
surviving two-way pairs would condition away exactly the easiest savings.
The raw diagnostic also exposes those post-compaction counts. Total input
words include ordinary singleton groups. These FC2 counts do not include
FC1 savings, other layers, memory layout, banking, clock timing or scatter.

## Elementary reference identity

With n independent decisions over candidates with probabilities p_j,
E[distinct candidates] = sum_j (1 - (1-p_j)^n). This follows by summing the
indicator that each candidate occurs at least once. Uniform alpha-way choices
give alpha * (1 - (1-1/alpha)^n). Sharing every k rows yields n=R/k when k
divides R. For R=128, alpha=2, k=16, the uniform reference is 1.9921875 inputs,
even though selector storage needs only one bit per sixteen rows.

Actual selectors are neither uniform nor assumed independent. The measured
counts differ substantially from this reference, especially when a candidate
is never selected anywhere. The identity is a standard occupancy argument,
not a novel theorem and not a fitted predictor of these models.

For an interface serving B input words per cycle without cross-tile multicast,
the measured necessary input words imply a volume lower bound divided by B.
That lower bound remains separate from a feasible cycle schedule and from
area, power or end-to-end latency. The [service-bound study](INPUT_SERVICE_BOUND.md)
states the additional assumptions for its particular impossibility result.

- [Protocol](SELECTION_OCCUPANCY_PROTOCOL.md)
- [Checkpoint-prefix extension](SELECTION_OCCUPANCY_EXTENSION.md)
- [252 exact mask checks](results/selection_occupancy_v2.json)
- [Audited counts, both row orders](results/selection_occupancy_summary.json)
- [Quality/service plot](figures/selection_occupancy/quality_service.png)
