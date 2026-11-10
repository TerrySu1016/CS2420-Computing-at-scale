# Novelty and implementation boundaries for A–D

Primary sources inspected 2026-11-09. This is a bounded prior-art check, not a
claim of an exhaustive novelty search.

## A: vector sharing is related to established sparse formats

[VENOM, SC 2023](https://arxiv.org/pdf/2310.02065), sections 3, 4.2 and 5–7,
uses two levels: a V-row block chooses four input columns, and each row then
retains two of those four. Thus rows share an input candidate set while keeping
independent 2:4 choices. It studies V-dependent efficiency/accuracy and uses
second-order pruning on BERT. Our strict one-input-per-pair choice shared by
k rows is a different, more restrictive mask family, closely related to
vector-wise pruning. Neither shared row structure nor a granularity/quality
tradeoff is a new idea by itself. Do not call the proposed k axis a previously
missing concept without qualifying the specific MX execution setting.

[Tile-Wise Sparsity, SC 2020](https://arxiv.org/pdf/2008.13006), section III,
prunes rows and columns inside GEMM tiles and reorganizes tiles for execution.
It is broader than taking k=128 in our fixed paired-column mask. Those are
related regularity choices, not identical algorithms or a reproduced baseline.

Our A experiment is a test of a strict shared selector on the same RIA pairs
and LS protocol. The potential contribution is a controlled quality/circuit
tradeoff on a stated MX-style macro. The macro must be synthesized because
registers, activation conversion, fanout buffers and routing do not obey a
universal 1/k area law. A decrease in selector bits alone proves no speedup.

## Row reordering has graph constraints

For an FFN with pointwise activation, permuting FC1 output rows and its bias
can be exactly canceled by the corresponding FC2 input-column permutation.
The current packing primarily acts on FC2. Permuting FC2 output rows changes
the residual-stream coordinates and cannot generally be canceled by changing
one following matrix: the residual addition, normalization and all consumers
must agree. Our clustering pilot computes the mask in a clustered order and
maps it back before evaluation. A physical implementation must supply output
placement/scatter, whose cost has not been measured here.

Within-head attention reordering also needs consistent Q/K or V/O transformations;
head-local permutation alone is not a sufficient correctness argument. This
pilot does not permute attention rows.

## B and C change the evidence, not automatically the method novelty

A third OPT size can test transfer but cannot isolate size from checkpoint
training or establish a scaling law. Comparisons require each model's own dense
reference and a strengthened same-quality baseline. A common 90% column/work
budget does not imply a common quality target.

Fixed-mask recovery uses gradients and additional training data. Identical
tokens, optimizer settings and endpoint selection make it a useful comparison,
but a successful recovery result must be described as limited recovery training.
It cannot support the original no-gradient claim.

## D: credit the mixed-option optimization

[HSP v1](https://arxiv.org/html/2610.15781v1), sections 3–4 and appendices B–C,
already selects heterogeneous dense, fine-grained, block and coupled channel/head
options with an MCKP formulation and deployment cost models. The inspected
work does not present the specific shared-input selector macro or its global
area provisioning studied here. This does not make the general allocator new.
Our extension tests compiled producer costs and globally supported selection
granularity within that established approach.

Adding candidates guarantees an equal or better proxy optimum only when the
same feasible baselines are included. It does not guarantee improved end-to-end
calibration or held-out PPL. The new pilot therefore evaluates every declared
restriction and freezes a finalist before fresh-document confirmation.

Local primary copies: [VENOM](../../.cache/proposalc/papers/venom_2310.02065.pdf)
and [Tile-Wise Sparsity](../../.cache/proposalc/papers/tilewise_2008.13006.pdf).
