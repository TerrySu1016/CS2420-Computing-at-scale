# Matched-text context recovery pilot

Both complete trajectories and their deployment/continuation states passed audit. Long and short arms use identical token values, prediction targets, initial masks and update counts. Quality is development evidence.

| Context | Tokens | WT PPL | C4 PPL | Quality gate | Training seconds |
|---|---:|---:|---:|---|---:|
| 512 | 1,048,576 | 32.70693 | 25.33587 | False | 367.3 |
| 2048 | 1,048,576 | 32.32187 | 25.27572 | False | 503.9 |
| 512 | 4,194,304 | 32.11614 | 25.19477 | False | 1580.6 |
| 2048 | 4,194,304 | 31.60261 | 24.97950 | True | 2767.8 |

## Predeclared branch

{
  "context": 2048,
  "updates": 1024,
  "input_tokens": 4194304,
  "quality": {
    "validation": 31.602612711739255,
    "c4_development": 24.97950144161869
  },
  "dense_ratios": {
    "validation": 1.0972051350664083,
    "c4_development": 1.0734827319632685
  },
  "quality_gate_pass": true,
  "geometric_mean_ppl": 28.09657469856082,
  "training_seconds": 2767.762373100035,
  "endpoint_sha256": "795c79817163b5cc6783d08f23137f400b006ab64ba88060e73fb00e6591f83a"
}

A selected pilot requires equal-context, equal-target recovery of all four structural controls before a superiority claim. This pilot alone does not establish a paper main result. It neither opens confirmation data nor alters the hardware service assumptions.

The new short arm controls for the new training corpus. Comparisons against the earlier short-context study also change training documents. Attention computation and measured training time differ between contexts despite equal tokens, targets and optimizer updates. The long/short comparison includes both attention history and positional context.

[Protocol](CONTEXT_RECOVERY_PROTOCOL.md) | [Data](context_recovery_data.json) | [Numerical audit](results/context_recovery_summary.json)
