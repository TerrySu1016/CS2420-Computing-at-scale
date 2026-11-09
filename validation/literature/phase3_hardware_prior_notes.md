# Phase 3: hardware-allocation novelty check

Accessed 9 November 2026. These are bounded primary-source checks performed while the frozen moderate-budget experiment matrix was running. They do not alter its CC recipes or evaluation data. Earlier grouping/recovery sources remain in the [literature audit](../../ProposalC_Literature_and_Evidence_Audit.md).

## Direct overlap requiring attention

### HSP, arXiv 2610.15781v1, 11 October 2026

[Heterogeneous Structured Pruning Under Resource Constraints for Hardware-Efficient Large Language Models](https://arxiv.org/html/2610.15781v1).

**Checked:** primary method discussion, Appendix B.3 solver, and Appendix C.1–C.3 cost/kernel definitions. **Not reproduced:** code or reported measurements; publication status beyond the accessed preprint is not asserted.

HSP selects pruning structures and densities across LLM sublayers under resource constraints. Its multiple-choice allocation uses dynamic programming with cost-bin approximation; latency costs come from hardware profiles, and storage includes format metadata. Candidate structures include coarse head/channel removal and finer sparse formats. This directly overlaps with the general idea of allocating pruning decisions under a hardware budget. Our exact finite solver is exact only for our small declared proxy problem; that distinction does not establish novelty. A prospective contribution must specifically validate the benefits and costs of row-dependent column combining and its input network against appropriate existing resource-aware alternatives.

### PATCH, accessed arXiv 2509.23410v5

[PATCH: Learnable Tile-Level Hybrid Sparsity for LLMs](https://arxiv.org/html/2509.23410v5); [official repository](https://github.com/Paramathic/patch).

**Checked:** primary introduction and Sections 2–3 on the mask formulation. **Not reproduced:** implementation, training or speed measurements. Bibliography should cite the exact inspected version rather than inherit inconsistent venue labels from search aggregators.

PATCH learns whether tiles remain dense or use 2:4 sparsity, allowing intermediate overall densities and uneven allocation. Its mask probabilities are optimized with gradients while pretrained weights remain frozen. Therefore, mixed dense/sparse regions and moderate global budgets are already established ideas. Our no-gradient, selector-based execution differs, but a difference in mechanism is not evidence of a better quality–cost frontier. PATCH is a relevant stronger reference for a full paper; its optimization and kernel costs need separate accounting.

### SASP, arXiv 2411.10285v1, 15 November 2024

Pedro Palacios et al., [Systolic Arrays and Structured Pruning Co-design for Efficient Transformers in Edge Systems](https://arxiv.org/html/2411.10285v1).

**Checked:** primary introduction, Section III-A pruning and the simulation/RTL toolflow description. **Not reproduced:** system measurements or hardware artifacts.

SASP aligns zeroed weight blocks with systolic-array dimensions, ranks tiles globally and explores Transformer speech recognition through algorithm, system simulation and RTL levels. It also distinguishes the pruning tolerance of feed-forward and attention operations. Thus, matching pruning granularity to array size and observing unequal operator sensitivity are not new by themselves. Our packed columns preserve row-dependent survivors inside a group, whereas SASP removes whole tiles. That difference needs an equal-resource comparison with explicit input-routing costs.

### Tile-wise sparsity, arXiv 2008.13006v1, 29 August 2020

Cong Guo et al., [Accelerating Sparse DNN Models without Hardware-Support via Tile-Wise Sparsity](https://arxiv.org/html/2008.13006v1).

**Checked:** primary tile-pruning and global-allocation passages, including Sections V–VI. **Not reproduced:** training or kernels.

This work already combines tile-compatible sparsity with global importance ranking and an implementation that maps the resulting structure to dense GPU work. It is a historical reference against broad claims that hardware-aligned or globally nonuniform pruning is new. It uses a different structured pattern and deployment path from per-cell input selection.

## Additional lead, limited verification

[LSA: Layer-wise Sparsity Allocation for Large Language Model Pruning Based on Minimal Linear Reconstruction Error](https://openreview.net/forum?id=xq3lza5IjN), Zhiguo Yang et al., ICLR 2026. **Checked:** primary proceedings abstract returned by search and the [official repository README](https://github.com/BeiYazi0/LSA). **Pending:** full paper methodology and algorithm implementation. The proceedings page timed out; direct OpenReview PDF access returned a browser-verification challenge. The repository's allocation-source directory also could not be retrieved through the reader. These retrieval limits do not affect the local experiment matrix.

The abstract describes importance from a half-pruned reconstruction intervention and nonuniform allocation. The official README exposes layer-, block- and projection-level variants paired with established pruning methods. This is a relevant lead for our secondary reconstruction/sensitivity analysis. Do not attribute detailed solver behavior, reproduce its numerical claims as our results, or claim a new reconstruction-based allocation idea without reading the full method. The README's model/task results were not independently reproduced.

## Consequences for this project

The experiments remain worthwhile as feasibility and baseline checks. The candidate paper question is narrower: **under a specified input-delivery and array implementation, when does compensated, row-dependent packing improve the quality–resource frontier over graph-consistent coarse pruning and established tile/sparse alternatives?**

Reusing RIA, solving an allocation problem, and obtaining a favorable ideal tile count do not yet answer that question. The next hardware stage needs a concrete precision/dataflow contract, real latency/area or synthesis evidence, and compatible prior-work baselines. A negative result from the frozen sensitivity proxy should be reported rather than replaced after looking at held-out outcomes.
