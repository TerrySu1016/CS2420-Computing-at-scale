# Primary-source novelty boundaries

Read on 9 November 2026. These are bounded reading notes, not independent reproductions. The research question remains **when compensated column combining pays off after implementation costs**, not whether channel permutation or mixed sparsity was first invented here.

## Pool and Yu, NeurIPS 2021

[Channel Permutations for N:M Sparsity](https://papers.nips.cc/paper_files/paper/2021/file/6e8404c3b93a9527c8db241a1846599a-Paper.pdf), sections 2–4 and Algorithm 1: verified. The paper searches channel permutations to improve retained magnitude, using stripe optimization and bounded regressions to escape local minima. Compatible permutations can be absorbed into neighboring weights offline; forks and joins constrain which layers can have independent permutations. The stated workflow focuses on fine-tuning an existing dense network. Our optimized groups, swaps, and permutation equivalence are therefore not standalone novelty. The paper counts N **zeros** in N:M; our “one retained per alpha inputs” must be written explicitly to avoid convention ambiguity.

## PermLLM, NeurIPS 2025

[Learnable Channel Permutation for N:M Sparse Large Language Models](https://arxiv.org/html/2510.10136v1), sections 3–5: verified. It learns soft permutations with Sinkhorn normalization, hardens them by assignment, and uses straight-through gradients. Only permutation parameters are trained; base weights remain fixed. The objective compares dense and sparse outputs. Wanda/RIA supply importance metrics. Experiments include zero-shot tasks and a custom CUDA permutation kernel. Thus “post-training,” “weights frozen,” and “gradient-free” are different properties; adopting this component would change our no-gradient protocol. We currently use RIA partitions, not a reproduced PermLLM implementation. Its reported GPU kernel speedup does not measure our systolic selector network.

## SpeedSparse, SPICE 2026

[Author-hosted paper](https://webs.um.es/aros/papers/pdfs/salladi-spice26.pdf), sections 1–4: verified; [venue listing](https://webs.um.es/aros/research_by_topic.html). It fuses disjoint columns or rows, carries Boolean metadata, and preserves overlapping weights through residual matrices. It modifies BLIS microkernels for masked FMA on a single AVX-512 CPU core. Real workloads include pruned LLaMA/GPT matrices. This is direct prior art for executing fused sparse representations on conventional hardware. It is not our lossy, LS-compensated pruning comparison or a measurement of alpha-way systolic input selection. Kernel speedups must not be recast as whole-model language-quality results or evidence that Transformer compression is easier than CNN compression. No local SpeedSparse reproduction is claimed.

## HSP and the proposed hybrid

See the separate [HSP reading decision](./phase4_hsp_decision.md). Mixed sparsity under a deployment budget is already established. Any implementation here must be described as an HSP-style adaptation and tested against pure-method restrictions of the same candidate set and solver.

One further architecture constraint is essential: a chip provisioned with alpha-way selectors pays their area even when a particular layer uses channel deletion. Switching layer type does not recover that silicon area. A valid mixed method can save execution work or traffic; an equal-area comparison must charge the input network globally and state MAC, clock, memory and scheduling assumptions. Our frontend synthesis measures only one term of that accounting.

## LSA: official implementation inspected; full paper still inaccessible

The [official LSA repository](https://github.com/BeiYazi0/LSA) is a further reason not to claim calibration-error-based nonuniform sparsity as new. Read-only inspection of `main.py` and `layersp/blk.py` shows a second-moment reconstruction score, a configurable provisional pruning fraction, and separate layer/component allocation paths. This code inspection establishes overlap with reconstruction-informed allocation; it is not an LSA reproduction or a claim that our allocation rule is identical. The inspected scope does not establish a systolic column-combining input-network model.

The exact Git tree is `1c28cae299cf942b0eb2ef5ca582972506dc0d0c` (a tree identifier, not a commit). Immutable blob identifiers are retained in [source provenance](./lsa_source/provenance.json). `er.py` and `lod.py` are other allocation/diagnostic routines, not the LSA path selected in `main.py`. The [OpenReview paper](https://openreview.net/forum?id=xq3lza5IjN) could not be fully read because its PDF endpoints returned a browser-verification challenge. Its full equations, experimental protocol and reported claims remain pending primary-paper verification.

## RIA final-version retrieval boundary

The RIA component is grounded in the previously inspected official implementation (pinned revision `7bc55b06924659ea977f7804b773ce3ef0d55c2f`) and the previously read preprint methods. The [final ICLR proceedings PDF](https://proceedings.iclr.cc/paper_files/paper/2024/file/db6ccc979860d7a233ecaf588bb23512-Paper-Conference.pdf) timed out during this audit. Do not upgrade this to a full final-paper verification or imply a fresh official-result reproduction. No experimental setting was changed after these later reading checks.

## Claims currently excluded

- First channel permutation, first learned grouping, or first mixed-sparsity allocator.
- First execution of fused sparse columns on conventional hardware.
- A demonstrated Transformer-over-CNN advantage.
- A full-chip area, power, or measured end-to-end speedup inferred from selector-only synthesis.
- A positive same-quality hardware advantage inferred from an unfairly allocated channel baseline.

The fair coarse-grid outcomes are in [the development curve report](../PHASE4_CURVES.md). Refinement and new confirmation data can strengthen or refute the hardware-payoff hypothesis; they cannot retroactively make a generic component novel.
