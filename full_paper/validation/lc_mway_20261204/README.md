# Reproducing the multi-column LC ablation

This study extends fixed-c=1 LC to maximum group sizes 2, 4, and 8. The
[protocol](PROTOCOL.md) was written before new quality measurements.
The earlier two-column paper and its release remain unchanged.

The full signed-sum dictionary contains 4 / 12 / 136 candidate streams.
This is one explicit generalization; it does not establish an optimum over
all possible larger-group dictionaries or learned mixing coefficients.

Use the existing environment and frozen OPT assets described in
[the original reproduction guide](../../paper/lc_20261201/REPRODUCE.md).
Run commands from the repository root. New large outputs default to
`C:/CCResearch/lc_mway_20261204`; override `--output` on another system.

```bash
python -B -m pytest tests/test_lc_mway.py -q -p no:cacheprovider
python -B validation/lc_mway_20261204/campaign.py --model 125m --seed 0 --budgets .75 .875 --groups 2 4 8
python -B validation/lc_mway_20261204/summarize.py
python -B validation/lc_mway_20261204/plot.py
```

The campaign is sequential and finite: at most 45 minutes per configuration
and a four-hour outer limit. It stops on failure while preserving logs and
partial-layer endpoints. Completed configurations with matching source hashes
are skipped. Each run evaluates all WikiText validation windows and the same
C4 holdout with explicit FP16 prefix arithmetic. No cloud resources are
provisioned by these scripts.

The output directory contains `REPORT.md`, `summary.json`, plots, per-run JSON
and logs, source snapshots, fitted per-layer endpoints, and any newly needed
group partitions. Every completed setting enters the summary. Paired
bootstrap intervals compare against two-column LC with identical data and
layer budgets. Across-group differences include their size-specific grouping
heuristic, so this is not an isolated test of dictionary size alone.

Analytical pre-add and selector/storage counts must not be described as
measured area, power, or systolic-array speedup. Higher-group circuits have
not been physically synthesized in this study. GPU evaluation timing also
does not measure the intended array implementation.
