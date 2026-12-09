# Completed broadcasting-family cost boundary

All six circuits passed final connectivity, setup/hold and electrical checks. Both platforms choose their best eligible circuit and the direct platform may choose dense. This uses the old three-seed 350M quality frontier; the new stronger baseline grid and four predecode circuits remain pending.

| Workload | Input words/clock | Direct circuit | CC circuit | Paired cost-ratio range | All three favorable |
|---|---:|---|---|---|---|
| prefill 128 | 64 | broadcast_k8_a1 | broadcast_k8_a2 | 1.071112 to 1.072275 | False |
| prefill 128 | 128 | broadcast_k8_a1 | broadcast_k8_a2 | 1.024957 to 1.025232 | False |
| prefill 128 | 256 | broadcast_k8_a1 | broadcast_k8_a2 | 1.002053 to 1.002186 | False |
| prefill 2048 | 64 | broadcast_k8_a1 | broadcast_k8_a2 | 1.093125 to 1.093774 | False |
| prefill 2048 | 128 | broadcast_k8_a1 | broadcast_k8_a2 | 1.074991 to 1.075550 | False |
| prefill 2048 | 256 | broadcast_k8_a1 | broadcast_k8_a2 | 1.011716 to 1.011964 | False |
| decode 128 | 64 | broadcast_k8_a1 | broadcast_k8_a2 | 1.004352 to 1.004355 | False |
| decode 128 | 128 | broadcast_k8_a1 | broadcast_k8_a2 | 1.004352 to 1.004355 | False |
| decode 128 | 256 | broadcast_k8_a1 | broadcast_k8_a2 | 1.004352 to 1.004355 | False |
| decode 2048 | 64 | broadcast_k8_a1 | broadcast_k8_a2 | 1.012773 to 1.012775 | False |
| decode 2048 | 128 | broadcast_k8_a1 | broadcast_k8_a2 | 1.012773 to 1.012775 | False |
| decode 2048 | 256 | broadcast_k8_a1 | broadcast_k8_a2 | 1.012773 to 1.012775 | False |

A comparison restricted to matching cluster size can hide a better direct design. The [full audit](results/broadcast_frontier_summary.json) preserves both matched-cluster comparisons and all alternatives. Ratios are area times logical cycles, not measured full-chip speed or energy. Unmeasured memory/global costs and geometry scaling remain limitations. This result does not decide the pending predecode or survivor-selection studies.

The [comparator-effect figure](figures/broadcast_comparator_effect/comparison.png)
shows the 128-token, 256-word/clock example: the worst-seed matched-K4 ratio
is 0.997381, but independent circuit selection yields 1.002186. Both platforms
choose K8 at that frontier. Seed ranges are descriptive, not confidence
intervals over hardware or model populations.
