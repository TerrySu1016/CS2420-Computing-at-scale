# Context recovery with all four structural controls

All required trajectories completed. Sources, data identities, endpoints, masks, frozen parameters, update counts and checkpoint records passed audit. The comparison is development evidence from one compression pipeline per method.

| Method | Tokens | WT PPL | C4 PPL | Both within dense +10% |
|---|---:|---:|---:|---|
| CC + teacher | 4,194,304 | 31.60261 | 24.97950 | True |
| FFN fine + teacher | 4,194,304 | 32.69637 | 26.13519 | False |
| Heads + FFN + teacher | 4,194,304 | 31.49644 | 25.29926 | True |
| FFN KL allocation + teacher | 4,194,304 | 32.24622 | 26.09987 | False |
| SliceGPT 512 + teacher | 4,194,304 | 42.67706 | 36.06998 | False |

## Complete comparison

- 1024 updates: CC quality gate True; better on both datasets than every control False; geometric-mean ratio to strongest control (graph_heads) 0.995334.

Two percent geometric-mean advantage and strict two-dataset dominance are descriptive screens inherited from the teacher pilot; they do not replace the matched-quality cost comparison. Baselines that achieve the quality target using less work must be allowed to do so. No graph-versus-CC conclusion can exclude the head/FFN control or use unrecovered SliceGPT against a recovered candidate.

C4 paired intervals are conditional development bootstraps over 64 documents, not confidence intervals over independently compressed models. The reserved confirmation data remain unopened. The 8-by-4 connected macro and logical workload costs are reported separately; legacy hardware fields in recovery records are provenance only. Training times include teacher forward passes and concurrent laptop load, and are not a controlled runtime benchmark.

The head/FFN and SliceGPT runs use recomputed KL intermediates after a preserved, unnecessarily interrupted native attempt. Exact full-vocabulary loss/gradient tests pass. The two completed original controls are explicitly reused; see the [execution extension](CONTEXT_MEMORY_EXECUTION_EXTENSION.md).

- [Numerical audit](results/context_strong_controls_summary.json)
- [Quality figure](figures/context_strong_controls/comparison.png)
- [Corrected execution costs](STRONG_CONTROL_SCHEDULE_REPORT.md)
- [Paper evidence gates](PAPER_MAIN_RESULT_GATES.md)
