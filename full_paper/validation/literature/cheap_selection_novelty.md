# Bounded novelty audit: cheaper support decisions and tiny input transforms

Checked primary sources during this follow-up. This is a focused search, not a
proof of absence of related work. Neither a positive PPL result nor a new name
establishes a method contribution.

| Candidate | Closest inspected primary work | What can and cannot be claimed |
|---|---|---|
| Inverse-diagonal selection, sequential compensation | [SparseGPT, ICML 2023](https://proceedings.mlr.press/v202/frantar23a.html), and its [official code](https://github.com/IST-DASLab/sparsegpt/blob/master/sparsegpt.py) | Established second-order selection. Our mixed singleton/pair adaptation is a control; not a new algorithm. |
| Several survivor exchanges followed by one refit | [Combinatorial Brain Surgeon, ICML 2022](https://proceedings.mlr.press/v162/yu22f.html) | Simultaneous pruning interactions, support swaps and systematic compensation are established. Our exact pair constraint, cheap proposal and rowwise rollback are implementation choices requiring a direct method comparison. |
| Repeated support updates and refitting | [Gradient Hard Thresholding Pursuit, JMLR 2018](https://jmlr.org/papers/v18/14-415.html), [iCBS, 2024](https://arxiv.org/abs/2411.17796) | Alternating support selection/refitting and an optimization time-quality tradeoff are not new. Hardware-feasible support and measured preprocessing cost may be useful evaluation contributions. |
| Choose identity or a 2-input Hadamard before CC | [DenoiseRotator, NeurIPS 2025](https://arxiv.org/html/2505.23049v1) | Rotation to improve pruning is established. The tested difference is a fixed two-option, pair-local, add/sub-only transform with no rotation training. This narrow implementation distinction does not establish publication-level novelty. |
| Extend selectors to a shared dictionary of input sums/differences | [LUT-GEMM official implementation](https://github.com/dnotitia/qllm-infer/tree/2.0), [TENET primary paper](https://arxiv.org/abs/2509.13765) | Activation precomputation and lookup-based linear execution have direct prior art. A wider selector would require new area/routing measurements and fair precision/storage matching. Do not add it merely to make the method look different. |
| Couple a sparse-format decision to second-order saliency | [S3, April 2026 preprint](https://arxiv.org/html/2604.11315v1) | This source already unifies sparse layouts, blocks, scopes and coupled pruning with OBS/OBD, including efficient Schur updates and hardware mapping. Applying Hessian saliency to a format constraint is not automatically new. |

## Specific evidence and design decision

The pinned SparseGPT special case is tested numerically: contiguous 1:2 groups
produce the same support and propagated weights. For this study, exact LS is
then applied to that support, as it is to every other original-basis method.

The CBS paper explicitly treats simultaneous removal and a subsequent weight
update. Consequently, compensation-aware swapping cannot be advertised as an
unexplored idea. The local batch implementation predicts exchanges while other
coefficients are fixed, then evaluates their interaction by refitting the full
row and reverting a worse row. That is a useful cost-saving hypothesis to test,
with a modest novelty boundary.

DenoiseRotator learns orthogonal transformations to concentrate importance and
accounts for extra transformations during inference. Our two-point pair basis
uses neither a learned dense rotation nor a free-fusion assumption: it executes
explicit input add/sub after the original activation/nonlinearity. It still
belongs to the established transform-before-pruning family.

The most defensible current research claim is experimental: **how much of a
compensation-aware CC gain can be recovered with two fixed-support solves,
without changing the deployed selector format?** A positive outcome can remove
an inefficient component from the project. It does not by itself answer the
larger question of when CC beats structural pruning after physical costs.

## Candidate contribution to investigate, not a concluded novelty claim

A hardware-constrained preprocessing frontier could jointly report (i) held-out
quality, (ii) actual mux/metadata/tile costs and (iii) compression time. Compare
original-basis CC, cheap batch selection, expensive exact coordinate search,
and the pair-local transform under the same grouping and calibration protocol.
To become more than a benchmark, it needs a method that improves this frontier
against CBS/SparseGPT-style controls and generalizes beyond OPT-125M. The current
experiment is deliberately designed to expose failure at those boundaries.

The additional conditional-group pilot asks which fixed RIA pairs should share
a hardware column. Its use of single-weight OBS saliency is a proxy for a joint
group decision, not exact group OBS. The comparison against fixed-group OBS is
an ablation separating survivor selection from group placement. A positive
result may motivate a cost-aware packing study, but generalizing OBS to groups
has direct prior art (including S3 and ZipLM) and must not be renamed as a new
second-order pruning principle.
