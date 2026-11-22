# Collision coding on A100: sequential controls and size evidence

This is a one-seed development study. All methods use method-specific block-sequential calibration, 128 x 2048 seed-11 calibration tokens and 32 paired evaluation windows per corpus. All six linear maps in every OPT block are compressed; embeddings and the vocabulary output head are dense. No recovery training or gradient updates were used. The source snapshot and used tokens match across model sizes.

The corrected SparseGPT baseline uses the pinned kernel, its actual `add_batch` hooks, and its OPT script's block-sequential propagation, with 2:4 sparsity, blocksize 128 and damping .01. Our data protocol differs from its paper; these are not a reproduction of its published PPL values. C4 is a historical development sample from a training shard, not official validation or fresh confirmation.

The initial campaign's normalized-moment SparseGPT variant was not equivalent to the author routine: dead-input diagonal replacement interacts with the moment scale when computing damping. Only this control was rerun. All candidate and dense evaluations are reused unchanged. [The correction protocol](../../cluster_scale/GCP_COLLISION_SPARSEGPT_ERRATUM.md) and original raw records are retained; the headline table and gates below use the corrected control.

## What changed from ordinary column combining

For an input pair, replace `w_i*x_i + w_j*x_j` by one coefficient times one of `x_i`, `x_j`, `x_i+x_j`, or `x_i-x_j`. Ordinary pair CC permits the first two choices. The extra choices tie two effective weights to equal or opposite values; they do not delete one of them. This is half as many stored FP16 coefficients and coefficient multiplications inside the compressed linear maps, not 50% nonzero effective weights, total model parameters, or measured execution time. FP16 rounding of the pre-add is included in the software reference.

Pairings are shared across output rows and searched among 105 matchings inside each eight-input macro. Directions are chosen separately for each row. Isolated curvature-weighted constraint costs rank those matchings; they are not a global optimality guarantee. A single global constrained LS fit then adjusts all retained coefficients in the layer. The budgeted format enables the richer choices for exactly two of four pairs in every macro. No recovery training is performed.

For a row weight vector `w`, let `Q*w_tilde=0` encode its chosen pair directions and let `C=(H+lambda*I)^(-1)`, with `lambda=.01*mean(diag(H))`. The fit is the established constrained projection `w_tilde=w-C*Q^T*(Q*C*Q^T)^(-1)*Q*w`. This identity, LS compensation, and shape/gain coding are not claimed as new. A one-shot method can use calibration activations and linear algebra without gradient training; it is not data-free.

An algebraic novelty boundary is explicit: the four directions with a signed coefficient represent exactly scaled two-element ternary vectors, including zero via a zero coefficient. Calling the same set collision coding does not create a new quantizer. Pair selection, fitting and an executable hardware organization must provide a defensible contribution beyond this representation.

## Completed quality results

| Model | Dataset | Dense | INT8 RTN | Sequential SparseGPT 2:4 | Full codes | Budgeted codes |
|---|---|---:|---:|---:|---:|---:|
| facebook/opt-125m | wikitext_validation | 26.033 | 26.015 | 59.892 | 30.522 | 46.890 |
| facebook/opt-125m | c4_development | 25.681 | 25.745 | 46.849 | 28.987 | 38.658 |
| facebook/opt-1.3b | wikitext_validation | 13.854 | 13.835 | 23.074 | 14.606 | 18.967 |
| facebook/opt-1.3b | c4_development | 15.117 | 15.127 | 23.299 | 16.282 | 20.303 |

Original normalized-moment SparseGPT results (normalization ablation only):
- facebook/opt-125m: WikiText 59.205, C4 47.638.
- facebook/opt-1.3b: WikiText 23.318, C4 22.998.

| Model | Dataset | Candidate | PPL change from dense | Excess NLL recovered vs SparseGPT | Paired delta-NLL 95% interval | +10% quality target |
|---|---|---|---:|---:|---|---|
| facebook/opt-125m | wikitext_validation | coded4 | +17.24% | 80.9% | [-0.7065, -0.6434] | False |
| facebook/opt-125m | wikitext_validation | coded_budget2 | +80.11% | 29.4% | [-0.2617, -0.2275] | False |
| facebook/opt-125m | c4_development | coded4 | +12.87% | 79.9% | [-0.5112, -0.4521] | False |
| facebook/opt-125m | c4_development | coded_budget2 | +50.53% | 32.0% | [-0.2057, -0.1798] | False |
| facebook/opt-1.3b | wikitext_validation | coded4 | +5.43% | 89.6% | [-0.4858, -0.4292] | True |
| facebook/opt-1.3b | wikitext_validation | coded_budget2 | +36.91% | 38.4% | [-0.2178, -0.1752] | False |
| facebook/opt-1.3b | c4_development | coded4 | +7.70% | 82.8% | [-0.4022, -0.3172] | True |
| facebook/opt-1.3b | c4_development | coded_budget2 | +34.31% | 31.8% | [-0.1728, -0.1016] | False |

Intervals resample 32 windows in pairs, with 10,000 draws. They describe development-window variation and do not cover calibration seeds, adaptive selection or independent confirmation. Size trends compare penalties relative to each model's own dense baseline. Two OPT checkpoints cannot establish a universal scaling law or a Transformer-vs-CNN mechanism.

Full-code size contrast: compression excess-NLL at 1.3B minus excess-NLL at 125M on the same token windows (negative means less compression damage at 1.3B). This exploratory contrast uses 10,000 paired draws, seed 8421; it was added after the full-code size outcomes were visible and is not a new confirmation gate.
- wikitext_validation: -0.1062 nats, descriptive 95% interval [-0.1166, -0.0957].
- c4_development: -0.0469 nats, descriptive 95% interval [-0.0539, -0.0400].

## The INT8 constraint on the story

INT8 RTN is a symmetric per-row, weight-only reference: integer weights are dequantized for FP16 reference execution. It does not halve the number of coefficient multiplications. Nevertheless, its quality and storage results must remain visible. Full coding uses 16 coefficient bits plus 2 selector bits per pair, or 9 bits per original weight before pairing metadata. Budgeted coding uses 8.75 bits per weight with direct selection coding, before shared pairing/mode metadata. INT8 uses 8 bits per weight plus one FP32 row scale. Thus the current FP16-coded format is not a superior general-purpose storage compressor. A compute benefit requires an appropriate array and measured input-service, pre-add, selection and permutation costs.

## Scope of the multiplication reduction

For these OPT configurations, the six block linears cost `12*L*H^2` MACs per token, and a vocabulary projection costs `V*H`. At one vocabulary projection per token, halving the former gives the analytical linear-only work ratio `(12*L*H^2+V*H)/(6*L*H^2+V*H)`. Pinned model configurations verify the dimensions used here. This count omits attention products, nonlinear operations, tile padding, memory and timing; it is not a speedup.

| Model | Block-linear MACs/token | Vocabulary MACs/token | Dense / coded linear-only work |
|---|---:|---:|---:|
| facebook/opt-125m | 84,934,656 | 38,608,896 | 1.524x |
| facebook/opt-1.3b | 1,207,959,552 | 102,957,056 | 1.854x |

An unchanged head occupies a smaller share in the larger checkpoint. Other workloads, including prefill that projects only the last token, need their own counts. This analytical association does not explain the measured quality trend or establish a hardware benefit.

## Fixed-format algorithm test

The separate conditional-recoding screen keeps the old four-direction dictionary, pairings and inference cost fixed, and performs two bounded coordinate sweeps over joint within-eight constraint costs before one global fit. It reuses six historical layer probes.

- opt-125m: 0.0216% geometric-mean held-out rounded-NMSE improvement.
- opt-350m: 0.0375% geometric-mean held-out rounded-NMSE improvement.
- Prespecified 5% per-model algorithm-effect gate passed: **False**.

Do not promote this failed recoding component or attribute representation gains to it. [GPTVQ](https://arxiv.org/html/2402.15319v2), section 4, already develops Hessian-aware vector quantization and error compensation. Constrained LS, directional coding and coordinate search are not new by themselves. The candidate contribution would require a distinctive, effective hardware-constrained algorithm and matched-cost evidence.

## Shared third-direction variant

A second bounded screen allows axes plus one sum-or-difference direction shared across all output rows for each pair. It jointly selects this polarity and the within-eight pairing, then applies one constrained fit. It uses four shared pre-adds and eight logical mux equivalents, like the two-rich-pair format, but requires eight row-selector bits instead of six, plus shared polarity bits. These counts are not equal measured area. The exact stored budgeted endpoints are reused; their rounded-forward losses were independently replayed.

- opt-125m: +9.277% geometric-mean rounded-NMSE change versus the joint budgeted control.
- opt-350m: +3.788% geometric-mean rounded-NMSE change versus the joint budgeted control.
- Prespecified 5% per-model improvement gate passed: **False**.

This format is not promoted to cloud models or a new circuit. Its poor development result is retained alongside the positive full-code representation.

## Primary-source novelty boundary

| Work checked | Established component overlapping this project | Remaining distinction to demonstrate |
|---|---|---|
| [GPTVQ, section 4](https://arxiv.org/html/2402.15319v2) | Curvature-weighted VQ, weight compensation and hardware-oriented representation choices. | A useful array-specific constraint or method, beyond generic Hessian-aware coding. |
| [LUT-GEMM, section 3.1](https://arxiv.org/html/2206.09557v4) | Reuse of precomputed signed input combinations before applying scales. | A measured advantage of the restricted pre-add bank and systolic execution under matched costs. |
| [HADVQ, sections 2.2 and 3](https://arxiv.org/html/2611.22721v1) | Training-free magnitude/direction separation and curvature-aware treatment of sensitive channels. | The particular pairing and circuit restrictions, with an effective algorithm and fair comparisons. |

These checked primary sources establish overlap, not identity of their complete implementations with this candidate. An unsuccessful keyword search is not proof that the remaining combination is novel.

## Hardware feasibility

Hardware run status: **completed**. This is a separate shared FP16 pre-add and selection frontend. Input permutation, metadata SRAM, MAC arithmetic, complete array scheduling and CTS are outside its scope. It cannot establish net system acceleration.

| Receiver rows | Format | Frontend cell area (um^2) | Increase over ordinary frontend | Worst slack at 5 ns (ns) |
|---:|---|---:|---:|---:|
| 16 | ordinary_2of4 | 14047.46 | +0.0% | 3.967254 |
| 16 | full_codes | 23941.06 | +70.4% | 1.568101 |
| 16 | budget_codes | 17921.75 | +27.6% | 1.681299 |
| 128 | ordinary_2of4 | 109716.22 | +0.0% | 1.051015 |
| 128 | full_codes | 142738.79 | +30.1% | 1.661629 |
| 128 | budget_codes | 118910.25 | +8.4% | 0.829572 |

The initial hardware failure is preserved. The continuation uses explicit assignments after reading test-vector fields; identical RTL, netlist and oracle vectors then passed the diagnostic 768-cycle mapped test. Electrical reports, all simulation completion markers and source identities remain in the hardware result. No final-netlist functional or full hold certificate is claimed.

## Evidence and next gate

- [Frozen GPU protocol](../../cluster_scale/GCP_COLLISION_PROTOCOL.md).
- [OPT-125M raw record](opt125_result.json), [OPT-1.3B raw record](opt13_result.json), [numerical replay and input hashes](summary.json), [frozen source manifest](deployment_source.json).
- [Corrected SparseGPT raw record](correction_result.json) with unchanged parent identities.
- [Conditional algorithm protocol](../../routing_graph/CONDITIONAL_PROTOCOL.md) and [negative raw result](../../routing_graph/conditional_result.json).
- [Shared-polarity protocol](../../routing_graph/POLARITY_PROTOCOL.md), [frozen launch](../../routing_graph/polarity_launch.json), [negative raw result](../../routing_graph/polarity_result.json).
- [Local follow-up artifact audit](../../routing_graph/followup_artifact_audit.json): all 12 endpoint payload hashes and encoded-weight constraints passed, with frozen source identities checked.
- [Hardware protocol](../../../hardware/COLLISION_FRONTEND_PROTOCOL.md) and [preserved failure](../collision_frontend_20261122/result.json), [measured continuation](../collision_frontend_20261122c/result.json), [compiler continuation](../../../hardware/COLLISION_COMPILER_CONTINUATION.md).
- [Hardware archive manifest](../collision_frontend_20261122c/archive_manifest.json): six complete cases, source/library identities, vectors, mapped and final netlists, logs and physical outputs; the private GCS copy is identified by its [object metadata](../collision_frontend_20261122c/archive_gcs_object.json). [Archive verification](../collision_frontend_20261122c/archive_verification.json) checks all 126 member hashes and the GCS transport checksum.
- Endpoint payloads remain on persistent VM disks and in the private research GCS bucket. The local numerical replay checks recorded identities and window arithmetic; it is not a download-and-hash audit of every multi-gigabyte endpoint.

- [GCS inventory audit](gcs_inventory_audit.json): all 1,080 expected endpoint objects are present with recorded generations and transport checksums. The three raw JSON records match their GCS MD5 values. Endpoint payload SHA256 values remain recorded references, not independently verified downloads.
- [GPU execution completion](execution_completion.json), [final backup status](backup-status.json), [bootstrap completion](bootstrap-status.json). The cloud study finished and the workers stopped.

Eight focused unit tests passed during this stage: sequential calibration/gates (2), SparseGPT normalization (1), the independent FP16 oracle (1), conditional recoding (2), and shared-polarity selection (2). Numerical replay, local endpoint auditing and circuit validation above are separate checks; a full-project test suite was not run.

The next comparison should first add optimized/reordered axis-only CC or 2:4 with the same LS protocol at 1.3B, rather than treating contiguous SparseGPT as the strongest possible grouping control. The earlier 125M study contains such partition controls under a different calibration protocol; its numbers cannot be spliced into this table. Stronger weight-quantization controls and matched-quality costs remain required.

A paper claim still needs an effective novel method, a fresh-seed/new-data confirmation, another architecture and downstream tests, and a full cost comparison. Input service must supply two raw operands per coded coefficient; reducing multiplications does not halve activation bandwidth. Do not launch a larger sweep merely because one descriptive curve is favorable.

![Development quality and model-size evidence](figures/quality.png)
