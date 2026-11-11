# Historical OPT-1.3B scale point under the corrected execution contract

Secondary analysis of existing results; no new model run or confirmation data. The controls are the historical compensated FFN-only family. This is not a refined head/FFN comparison.

| Workload | Input words/clock | Direct layout | CC layout | CC/direct area-times-cycles |
|---|---:|---|---|---:|
| prefill 128 | 64 | graph / 0.875 | cc / 0.875 | 1.091084 |
| prefill 128 | 128 | graph / 0.875 | cc / 0.875 | 1.040928 |
| prefill 128 | 256 | graph / 0.875 | cc / 0.875 | 1.017931 |
| prefill 2048 | 64 | graph / 0.875 | cc / 0.875 | 1.123622 |
| prefill 2048 | 128 | graph / 0.875 | cc / 0.875 | 1.103954 |
| prefill 2048 | 256 | graph / 0.875 | cc / 0.875 | 1.019822 |
| decode 128 | 64 | graph / 0.875 | cc / 0.875 | 1.019540 |
| decode 128 | 128 | graph / 0.875 | cc / 0.875 | 1.019540 |
| decode 128 | 256 | graph / 0.875 | cc / 0.875 | 1.019540 |
| decode 2048 | 64 | graph / 0.875 | cc / 0.875 | 1.022176 |
| decode 2048 | 128 | graph / 0.875 | cc / 0.875 | 1.022176 |
| decode 2048 | 256 | graph / 0.875 | cc / 0.875 | 1.022176 |

Both platforms choose their least-cost option among the six timing-closed original/broadcast circuits; direct also has dense fallback. Values below one favor CC only under this stated cross-scale model.

## Same-budget C4 comparisons

- Budget 0.9: CC/graph PPL ratio 1.001117; nominal paired-document 95% interval [0.998210288326696, 1.0037441820549513]. Conditional on one construction and chosen after development outcomes.
- Budget 0.875: CC/graph PPL ratio 0.998401; nominal paired-document 95% interval [0.9933055740452755, 1.002946792517332]. Conditional on one construction and chosen after development outcomes.

## Limits

- Historical FFN-only structural controls, not a refined head/FFN frontier.
- One development calibration seed; neither a scaling law nor independent confirmation.
- Saved compact group identities suffice for this group-service schedule; no new support reconstruction or quality evaluation.
- Six completed circuits only; connected predecode is still pending.
- 8x4 macro area joined to 128x128 logical cycles is scaling sensitivity, not measured chip speedup.

The initial reporting-schema failure is preserved in the [execution extension](SCALE13_EXECUTION_EXTENSION.md). The CPU cache change preserves the earlier schedule equations; it is not a new hardware acceleration result.

[Complete numerical audit](results/scale13_execution_audit_v2.json).
