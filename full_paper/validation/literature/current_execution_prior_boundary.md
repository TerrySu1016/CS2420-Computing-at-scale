# Current prior-art boundary for the execution study

Primary sources inspected on 2026-11-10. This is a focused comparison, not an
exhaustive novelty clearance. Published performance numbers below are not
transferred to our precision, hardware, model or workload.

| Source | Inspected evidence | Consequence for this project |
|---|---|---|
| [SlimLLM, ICML 2025](https://proceedings.mlr.press/v267/guo25a.html), [method section](https://arxiv.org/html/2505.22689v1#S4.SS3) | Joint attention-head and FFN-channel pruning, nonuniform layer ratios, and regression recovery already exist. Section 4.3 fits a scale and offset per output dimension and folds them into the final projection. This is not the same optimization as our full retained-coefficient anchored LS solve. | Neither joint head/channel pruning nor regression recovery is a new contribution. Our baseline is an explicit controlled family, not a reproduction of SlimLLM or proof of superiority to every structured pruner. A broad positive pruning claim would need that additional comparison. |
| [Hybrid Systolic Array, ISLPED 2025](https://arxiv.org/html/2507.09010v1) | The paper explicitly separates matrix-matrix prefill from matrix-vector decode and co-designs MXINT4 execution, memory access and nonlinear units. | Prefill/decode separation and matching hardware to workload are established ideas. Our FP16/FP32 connected-macro study cannot inherit this design's utilization, throughput or area results. |
| [SISA, Euro-Par 2026](https://arxiv.org/html/2603.29913v1) | Independently scheduled slabs can fuse into a larger array. Section 3.1 describes global/slab-local/output buffers, SRAM banking and double buffering. | Small or skewed shapes can favor alternative direct-array organizations. Our serial-preload service boundary applies to its declared circuit, not all systolic arrays. Area extrapolation without memory/banking remains a sensitivity study. |
| [SPDP, PVLDB 2026](https://arxiv.org/html/2607.21985v2) | The paper combines static weights and dynamic activation pruning, with a shared tiled-column bitmap representation and distinct GPU kernels for prefill and decode. Dynamic pruning is used in decode, while prefill exploits static sparsity. | Input-dependent skipping and phase-specific sparse kernels are direct prior art. Counting support occupancy does not implement activation skipping. Our scalar-array boundary does not rule out these GPU execution contracts. |
| [FPGA Co-Design for N:M Sparse and Quantized Inference, 2025 preprint](https://arxiv.org/html/2512.24713v1) | Sections 3--5 describe N:M/INT4 preparation, component benchmarks and a LLaMA scaling analysis. Its conclusion explicitly leaves a full empirical FPGA and end-to-end LLaMA evaluation to future work. | This is related format/hardware work. Do not describe its projected LLaMA numbers as measured full FPGA inference. Equally, our own small macro and logical-model join must not be presented as full-chip measured acceleration. |

## Claim discipline

### Additional focused search, 2026-11-10

The indexed ACM primary article text for [SLIM, TECS 2026](https://doi.org/10.1145/3750727)
describes low-rank activation prediction with adaptive thresholds, coupled to
near-storage FFN processing and DRAM processing-in-memory for attention.
The retrieved methodology distinguishes GPU baseline measurements from the
custom accelerator's synthesis and simulation. This input-dependent weight
fetching contract is different from fixed row-dependent column packing.
Its reported system gains cannot be transferred to our arithmetic, platform
or workloads. The direct DOI fetch returned HTTP 403; this note is based on
the indexed primary text, not a downloaded full-PDF verification. The focused
search does not establish exhaustive novelty clearance or a first-use claim.

The candidate contribution is a reproducible answer to a specified question:
when does a quality-eligible packed layout offset the input, metadata and
connected-circuit cost relative to equally optimized structural alternatives?
The value must come from new, independently checked evidence about that
boundary. Standard regression, pruning scores, dynamic programming, broadcast,
format predecode, phase separation and area-times-cycle algebra remain prior
art. The absence of an identical title in a search is not evidence of novelty.

The current comparison supports only the explicitly implemented OPT and
FP16/FP32 array contracts. A positive development point is insufficient; a
negative point is not a proof that all CC, GPU sparsity or quantized arrays fail.

## Two additional primary-source checks

**SnipSnap (Wu, Fang, Wang; ASP-DAC 2026).** Read Sections III--IV of the
[arXiv v1 text](https://arxiv.org/html/2509.17072v1) and the
[official presentation](https://www.aspdac.com/aspdac2026/archive/pdf/6B-1.pdf).
It jointly searches sparse formats and dataflow from specified sparse
workloads. Its very large speedups concern exploration runtime; inference
metrics are separate. Section IV-E cites other accelerators' area overheads,
rather than synthesizing every newly selected format. Generic format/cost
co-design is therefore established. Our distinct candidate is an independently
tested post-training quality/cost boundary with connected circuits. No search
or inference superiority over SnipSnap has been tested.

**STA/IDP (Fang, Zhou, Wang; TVLSI 2022, DOI 10.1109/TVLSI.2022.3197282).**
Read relevant algorithm, DMME/data-access and evaluation sections of the
[arXiv manuscript](https://arxiv.org/pdf/2208.06118); journal metadata is
[publisher-confirmed](https://ieee-cas.org/media/algorithm-hardware-co-optimized-framework-accelerating-nm-sparse-transformers).
Its systolic PE selects N activations from M candidates; banking and multicast
support delivery. Experiments use recovery finetuning and 16-bit fixed-point
hardware. Selection-based sparse Transformer execution, banked delivery and
selector-cost comparison are direct prior art. Our no-gradient OPT study,
compensated structural controls and FP16/FP32 service contract differ; these
differences do not alone establish novelty. The read manuscript is not a
verified byte-identical final journal PDF.

The original Kung et al. ACM DOI endpoint returned HTTP 403. A later read of
the [author-hosted proceedings PDF](https://www.eecs.harvard.edu/~htk/publication/2019-asplos-kung-mcdanel-zhang.pdf)
succeeded: 14 pages, ASPLOS 2019 proceedings citation and DOI
10.1145/3297858.3304028 on its first page. Sections 4.2--4.3 corroborate the
bit-serial MX input contract already recorded in the
[earlier hardware note](original_mx_input_contract.md). Our FP16/FP32 scalar
implementation remains a different datapath. This resolves access to the
author-hosted proceedings-formatted copy, without claiming a byte comparison
against the inaccessible ACM download.
