# Sequential shared pairing: primary-source novelty audit

Checked 22 November 2026. This audit accompanies the
[new algorithm protocol](../cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md).
Search did not prove uniqueness. None of the papers below was executed as a
full independent reproduction in this campaign.

| Primary source inspected | Overlap established by that source | Consequence for this project |
|---|---|---|
| [GPTVQ v2](https://arxiv.org/html/2402.15319v2), section 4, algorithms 1/2 and appendix A | Sequential curvature-aware vector coding, compensation of remaining weights, then codebook optimization with assignments fixed. | Error propagation and a final continuous refit are established. Isolate the shared-pair selection variable with identical propagation/refitting controls. |
| [PermLLM, NeurIPS 2025](https://papers.neurips.cc/paper_files/paper/2025/file/1d3fe3adb016edebc4fa615c25d22cb0-Paper-Conference.pdf), sections 3 and 4 | Blockwise permutations use Sinkhorn relaxation, Hungarian hardening and straight-through gradients; output cosine loss trains permutation parameters while weight matrices remain fixed. | Learning a blockwise permutation from reconstruction error is not new. The candidate uses no gradients and chooses a restricted matching after error propagation; usefulness and originality of that combination remain unproved. |
| [JointQ v1](https://arxiv.org/html/2611.20384v1), abstract and section structure (16 November 2026 preprint) | Discrete integer moves are evaluated with analytical scale updates under coupled Hessian information, with joint scale re-solves and warm-start selection. | Generic joint discrete/continuous search, conditional scale fitting and fixed-format refinement are unavailable as novelty claims. Detailed algorithm equivalence and a direct adapted comparator remain to be checked. |
| [VPTQ, EMNLP 2024](https://aclanthology.org/2024.emnlp-main.467.pdf), sections 3.2 and 4 | Second-order VQ, Hessian-weighted initialization, optional residual/outlier codebooks and optional fine-tuning. | No blanket claim of first second-order vector compression or no-gradient code construction. Compare representation, preprocessing and inference costs explicitly. |
| [AQLM, ICML 2024](https://proceedings.mlr.press/v235/egiazarian24a.html), proceedings abstract | Input-adaptive additive quantization and transformer-block codebook optimization. | Input-aware coding and multi-parameter compensation are established. Its storage target differs from the proposed array format. |
| [Original CNN column combining](https://arxiv.org/abs/1811.04770), abstract and publication metadata | Row-dependent survivor packing with retraining and systolic implementations. | Preserve the original CC attribution; its retraining choice cannot prove that CNN one-shot compression is impossible. |

## Narrow hypothesis currently tested

After previous eight-input regions have been approximated, reselect the next
row-shared matching using its compensated conditional target. Retain the
existing four-direction code alphabet, metadata scope and inference reference.
Compare against forward AND reverse fixed-pair compensation, as well as static
directional coding. The candidate must pass the predeclared multi-domain gate.

This comparison tests whether the particular search decision helps; it does
not prove the algorithm is historically new. In particular, an adaptive
grouping/permutation variant of VQ could subsume it. A submission needs a
precise comparison of feasible sets, update rules, deployment formats and
offline costs, ideally including an adapted strong fixed-format comparator.

## Claims ruled out now

- First to use LS, OBS curvature or error propagation for one-shot compression.
- First to learn channel permutations from output discrepancies.
- A new quantizer merely because scaled pairwise ternary vectors are renamed.
- A novel algorithm because it beats a weaker sparsity format.
- Improved downstream accuracy, hardware speed or independent generalization
  inferred only from the new development PPL measurements.

The [paper working draft](../../ProposalC_Algorithm_Paper_Working_Draft.md)
keeps these boundaries alongside the experimental method.
