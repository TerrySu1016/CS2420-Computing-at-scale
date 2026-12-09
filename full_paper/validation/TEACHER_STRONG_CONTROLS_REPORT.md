# Teacher recovery with all four structural controls

All required trajectories completed. Sources, data identities, endpoints, masks, frozen parameters, update counts and checkpoint records passed audit. The comparison is development evidence from one compression pipeline per method.

| Method | Tokens | WT PPL | C4 PPL | Both within dense +10% |
|---|---:|---:|---:|---|
| CC + CE | 1,048,576 | 33.55778 | 25.35651 | False |
| CC + teacher | 1,048,576 | 32.55729 | 25.29716 | False |
| FFN fine + teacher | 1,048,576 | 34.06517 | 26.71538 | False |
| Heads + FFN + teacher | 1,048,576 | 32.42526 | 25.78910 | False |
| FFN KL allocation + teacher | 1,048,576 | 33.21219 | 26.75061 | False |
| SliceGPT 512 + teacher | 1,048,576 | 47.88800 | 44.75054 | False |
| CC + CE | 4,194,304 | 34.10585 | 25.42898 | False |
| CC + teacher | 4,194,304 | 32.14610 | 25.20595 | False |
| FFN fine + teacher | 4,194,304 | 33.11072 | 26.14645 | False |
| Heads + FFN + teacher | 4,194,304 | 31.90375 | 25.40003 | False |
| FFN KL allocation + teacher | 4,194,304 | 32.41078 | 26.15832 | False |
| SliceGPT 512 + teacher | 4,194,304 | 46.71829 | 40.68437 | False |

## Complete comparison

- 256 updates: CC quality gate False; better on both datasets than every control False; geometric-mean ratio to strongest control (graph_heads) 0.992431.
- 1024 updates: CC quality gate False; better on both datasets than every control False; geometric-mean ratio to strongest control (graph_heads) 0.999949.

Two percent geometric-mean advantage and strict two-dataset dominance are descriptive screens inherited from the teacher pilot; they do not replace the matched-quality cost comparison. Baselines that achieve the quality target using less work must be allowed to do so. No graph-versus-CC conclusion can exclude the head/FFN control or use unrecovered SliceGPT against a recovered candidate.

C4 paired intervals are conditional development bootstraps over 64 documents, not confidence intervals over independently compressed models. The reserved confirmation data remain unopened. The 8-by-4 connected macro and logical workload costs are reported separately; legacy hardware fields in recovery records are provenance only. Training times include teacher forward passes and concurrent laptop load, and are not a controlled runtime benchmark.

- [Numerical audit](results/teacher_strong_controls_summary.json)
- [Quality figure](figures/teacher_strong_controls/comparison.png)
- [Corrected execution costs](STRONG_CONTROL_SCHEDULE_REPORT.md)
- [Paper evidence gates](PAPER_MAIN_RESULT_GATES.md)
