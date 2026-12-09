# One-Shot Column Combining and Directional Coding for Transformers

**Algorithm-centered working manuscript, 22 November 2026.** This is a new
version; the original proposal and earlier completed feasibility manuscript are
preserved. The [campaign report](validation/results/gcp_sequential_20261122a/REPORT.md)
tracks completed and pending endpoints. Results are linked, not filled with
predicted numbers. This document is not submission-ready.

## Abstract

Column combining replaces several logical matrix columns with a smaller set
of physical columns whose cells select different input activations. Applying
this idea after language-model training poses two coupled problems: choosing
which inputs share a column and compensating the approximation without
gradient recovery. We study a restricted extension in which a cell selects an
input or a sum/difference of two inputs before a single coefficient
multiplication. Within each eight-input region, four pairings are shared across
output rows, while direction codes and coefficients vary by row. We test
whether constructing these shared pairings after propagating earlier
approximation errors improves over static pairings under an unchanged
inference format. Our evaluation separates the effects of the representation,
error propagation, and learned pairing using strong same-format controls,
ordinary column combining and optimized 2:4 sparsity. Historical OPT evidence
supports a quality advantage of the richer representation over SparseGPT at
equal coefficient count, but does not establish a new algorithm or a net
hardware advantage. A new two-architecture, three-domain campaign tests the
algorithmic hypothesis. Its frozen gates, raw losses and remaining publication
requirements are reported explicitly.

## 1. Introduction

A sparse matrix can preserve more useful weights than a narrower dense matrix
at the same number of coefficient multiplications. It can also require more
input delivery, selectors and metadata. Column combining makes this tradeoff
concrete: output rows sharing a physical column may require different original
activations. Thus an accuracy improvement at a fixed retained-weight count is
insufficient to establish a useful accelerator.

The present research asks a narrower algorithmic question: **can a
post-training procedure choose shared column routes that improve held-out
language-model quality without enlarging the inference format?** This avoids
crediting a larger dictionary or additional multipliers to an optimization
algorithm. We distinguish three effects: allowing richer pair directions,
analytically propagating approximation errors, and adapting the shared pairing
to those updated weights. Only the last effect is the new candidate tested in
the current campaign.

The hypothesis is that a pairing selected on the original dense matrix can
become inappropriate after earlier groups have been approximated. A sequential
construction can select each shared pairing from its current conditional
target. This is plausible rather than guaranteed: greedy decisions can harm
later groups, and a global coefficient refit can remove much of the apparent
benefit. Forward and reverse construction orders and fixed-pair propagation
controls make these alternatives measurable.

The paper must earn an algorithm claim through a useful effect under the same
format, independent replication, and a distinction from existing methods. A
renaming of ternary coding, least squares, or error propagation does not meet
that standard. If the candidate fails, its result belongs in the research
record and the earlier feasibility study remains a separate manuscript.

## 2. Background and related work

[Kung, McDanel and Zhang, ASPLOS 2019](https://arxiv.org/abs/1811.04770)
introduced column combining for sparse CNN systolic execution, including
row-dependent survivor choices and retraining. That study motivates the
execution constraint; its use of retraining does not establish that retraining
is necessary for CNNs or that Transformers are inherently easier.

Channel permutation and activation-aware grouping precede this project.
Pool and Yu, RIA and PermLLM therefore constrain claims about simply learning
which columns share a sparse group. Their detailed boundaries are recorded in
the [existing literature audit](ProposalC_Literature_and_Evidence_Audit.md)
and the [scale-related prior-work update](validation/cluster_scale/PRIOR_ART_SCALE_UPDATE.md).
Those studies are not reproduced merely by a component called RIA-style.

[GPTVQ](https://arxiv.org/html/2402.15319v2), section 4, already combines
curvature-weighted vector quantization with sequential error compensation;
its appendix also optimizes codebooks after assignments are fixed.
[AQLM](https://proceedings.mlr.press/v235/egiazarian24a.html) uses
input-adaptive additive quantization and joint codebook optimization.
[VPTQ](https://aclanthology.org/2024.emnlp-main.467/) develops second-order
vector post-training quantization. These works make generic claims of
Hessian-aware coding or compensating future columns unavailable to us.

Our candidate searches a discrete pairing shared across output rows within an
eight-input hardware region, after propagating previous region errors. The
dictionary is restricted to two axes and their sum/difference. This is a
specific experimental distinction, not proof that no prior method includes it.
A direct algorithm/code comparison with these works remains necessary before
writing a first-of-its-kind claim. A full-format hardware comparison must also
include lookup/pre-add approaches such as LUT-GEMM.

The [new primary-source audit](validation/literature/sequential_pairing_boundary_20261122.md)
also verifies PermLLM's gradient-based permutation learning and identifies the
recent JointQ preprint as overlapping joint discrete/continuous refinement.
These are additional reasons to test a precise constrained algorithm rather
than claim novelty for LS or reconstruction-driven grouping.

## 3. Problem and executable representation

Let W have R output rows and N input columns, and let X contain T calibration
activation vectors. Define H = XX^T/T and A = H + lambda I, with
lambda = 0.01 mean(diag(H)). We minimize the anchored reconstruction objective

\[
J(\widehat W)=\| (\widehat W-W)X\|_F^2/T
             +\lambda\|\widehat W-W\|_F^2.
\]

Split the original inputs into contiguous groups of eight. Each group has a
perfect matching of four pairs, shared by all R output rows. For pair (i,j),
row r stores one coefficient c and a direction

\[
d\in\{(1,0),(0,1),(1,1),(1,-1)\},\qquad
(\widehat w_{ri},\widehat w_{rj})=c d.
\]

Ordinary pair CC uses the first two choices. The latter choices tie two
effective weights to equal or opposite values; they retain their combined
contribution with one coefficient multiplication. With signed c this set is
exactly the set of scaled two-dimensional ternary vectors, including zero.
This algebraic equivalence is an explicit novelty boundary.

N/2 coefficients and N/2 two-bit direction codes are stored per output row.
With 16-bit coefficients the main payload is nine bits per original weight,
before shared pairing metadata. It is not a better storage compressor than
the INT8 reference. The effective matrix need not be 50% sparse. Embeddings,
norms, biases and the vocabulary head remain dense, so whole-model storage and
work savings are smaller than the per-linear coefficient reduction.

Inference forms the selected activation feature, rounds pre-adds to the
coefficient dtype, multiplies by c, and accumulates. Our PyTorch reference
explicitly implements these rounded features. It uses expanded dense tensors
and is neither a deployment kernel nor a latency benchmark. OPT uses FP16;
Qwen uses BF16 after a historical FP16 dense numerical failure. FP16 circuit
measurements cannot stand in for a BF16 implementation.

## 4. Sequential conditional shared pairing

### 4.1 Conditional target and error propagation

Let C=A^{-1} and let U be upper triangular with C=U^T U. Order entire
eight-input regions forward or backward, preserving their original boundaries.
After earlier regions have been fixed and their error propagated, let B denote
the current region and R the remaining unprocessed coordinates. The
conditional metric for B is

\[
M_B=(U_{BB}^{T}U_{BB})^{-1}.
\]

For a current row target t and a proposed pairing/direction dictionary
D of shape 8 by 4, its four coefficients are obtained analytically:

\[
c=(D^TM_BD)^{-1}D^TM_Bt.
\]

After choosing the shared pairing and row-specific directions, let V_B be the
fitted weight region. For row-vector weights the unprocessed target updates as

\[
W_R\leftarrow W_R-(W_B-V_B)U_{BB}^{-1}U_{BR}.
\]

This is the standard Schur-complement minimizer while the remaining
coordinates are unconstrained. An independent primal test checks it against
solving the remaining quadratic system directly. Its exactness does not make
the entire greedy discrete search globally optimal.

### 4.2 Shared discrete search

There are 105 perfect matchings among eight inputs. For each candidate pair,
isolated conditional constraint costs choose a direction per row. Summing
these costs across rows ranks matchings approximately. We evaluate the best
two matchings and the static incumbent with exact four-coefficient macro fits,
then select the lowest summed conditional objective. When retaining the
incumbent pairing, each row can also retain its original direction assignment
if its conditional fit is better. The shortlist is fixed before evaluation.

The fixed-pair control receives the identical conditional metric, direction
selection, incumbent-direction comparison, error propagation and final refit.
It differs only by restricting the proposal list to its original pairing.
Separate forward/reverse controls prevent attributing an ordering effect to
learned routing. Pairing-change counts are logged, but a nonzero count is not
evidence of improved language-model quality.

### 4.3 Final fit and offline cost

For fixed directions, each row's constraints can be written Q w_hat = 0.
The final anchored fit is the established projection

\[
\widehat w=w-CQ^T(QCQ^T)^{-1}Qw.
\]

Coefficients are cast to the model dtype before execution. The exact-real
objective guarantee does not remove floating-point rounding effects. All
controls receive the same ridge and analytic refit. Offline timing and endpoint
identities are stored for every linear map. Dense inverses and per-row
constraint solves are expensive; preprocessing scalability must be assessed
separately from inference cost.

The implementation is [sequential_pairs.py](ccpack/sequential_pairs.py).
The [focused tests](tests/test_sequential_pairs.py) cover an independent Schur
solve, both model architectures, FP16/BF16 format preservation, reverse mapping,
and rejection of an incomplete or insufficiently strong gate result.

## 5. Experimental design

The [frozen protocol](validation/cluster_scale/GCP_SEQUENTIAL_PROTOCOL.md)
specifies nine endpoints on OPT-125M and Qwen2.5-0.5B: dense, INT8 RTN,
axis-only CC, optimized shared-partition 2:4, static directional coding,
fixed-pair propagation in both orders, and learned-pair propagation in both
orders. Every attention/FFN linear is compressed (six per OPT block, seven
per Qwen block). All methods use seed-59 calibration with 128 sequences of
2048 tokens and method-specific earlier compressed blocks.

Primary development corpora are 32 historically used WikiText validation
windows and 32 fresh official-C4 validation documents. A secondary domain check
uses the first 16 processed PTB validation windows; its source <unk> tokens are
retained. The manifest fixes checkpoint revisions, source assets, text IDs,
token IDs and hashes. Thirty-two additional C4 documents remain reserved and
are not evaluated by this campaign. Native-tokenizer PPL is only compared
within each model; cross-model effects use each model's own dense reference.

Each candidate must improve by at least 0.03 nats and recover at least 10% of
the strongest same-format control's excess NLL on both primary corpora, stay
within a 20% PPL increase over dense, and avoid more than 0.01-nat regression
on PTB. If both orders pass, the larger worst-primary-corpus gain determines
selection, with forward winning exact ties. Only an eligible candidate can
advance to OPT-1.3B or Qwen2.5-1.5B within the bounded worker time.

We report 10,000 paired window bootstrap draws with seed 421. These are
descriptive development intervals after adaptive selection; they do not
represent calibration-seed uncertainty or independent confirmation. Ordinary
CC and learned 2:4 remain essential broader baselines even though their
hardware formats differ from full directional coding.

## 6. Evidence available and results to be established

The [new campaign report](validation/results/gcp_sequential_20261122a/REPORT.md)
contains the current raw results, all failed/pending endpoints and gate state.
Its tables must be finalized before an abstract can claim an algorithm win.

The completed OPT-125M pilot does **not** pass the new-method gate. Forward
conditional pairing changes 4,276 shared matchings and improves WikiText/C4
PPL from 30.9618/28.6272 for static coding to 30.8234/28.4958, respectively.
Those primary-corpus gains are only 0.00448/0.00460 nats. The reverse candidate
is worse than static coding on both corpora. The forward method improves PTB
to 46.3355 from the strongest same-format control's 47.1456, but a favorable
secondary domain does not override the failed primary gate. No OPT-1.3B
candidate promotion follows. This distinguishes active pairing changes from a
useful algorithmic contribution.

Historical full-format evidence on OPT is positive at the representation
level. With all block linears compressed and one calibration seed, the PPL
penalty of full coding relative to dense falls from 17.24%/12.87% on
WikiText/C4 at 125M to 5.43%/7.70% at 1.3B. These C4 documents belong to an
older training-shard development sample. The
[complete report](validation/results/gcp_collision_20261122a/REPORT.md)
retains the corrected SparseGPT control and INT8 comparison. The new campaign
uses a different calibration seed and new C4 documents; its results cannot be
mixed into that historical table as if the protocols were identical.

Earlier residual-routing and shared-shift screens failed their fixed promotion
gates. Direction updates improved local reconstruction by about 4%, while
post-fit re-pairing accepted zero changes. Those results motivate a different
construction path, not a claim that the new path must work. See the
[complete unsuccessful screen report](validation/routing_graph/STRATEGY_SCREEN_REPORT.md).

Historical hardware evidence is also restrictive. For the full-code frontend,
cell-area overhead relative to the ordinary 2:4 frontend drops from about
70.4% at 16 rows to 30.1% at 128 rows. This omits MACs, permutation, SRAM,
clock-tree synthesis and complete-array timing. The lower-overhead budgeted
format lost too much quality. These measurements neither establish a net
acceleration nor certify the new BF16 endpoints.

## 7. Claim-to-evidence conditions for a paper

| Proposed claim | Evidence needed | Current role |
|---|---|---|
| A new pairing algorithm improves quality at fixed representation | Beat static and same-order fixed-pair propagation; repeat with new calibration seeds | Current GPU screen; unconfirmed |
| Improvement generalizes | Freeze one algorithm, evaluate untouched C4 plus downstream tasks on both architectures | Reserved data prepared; new method not confirmed |
| Larger models benefit more | Same scope/tokens within each family, relative-to-dense contrasts, multiple sizes and seeds | Historical OPT representation trend; new algorithm scale-up conditional |
| Quality buys useful computation savings | Compare ordinary CC, optimized 2:4, coupled structural pruning and quantization under explicit costs | New quality controls underway; full cost comparison incomplete |
| Input coding improves deployment | Full connected implementation with dtype-correct pre-adds, selectors, routing and memory costs | Frontend-only FP16 measurements available |
| Transformers are easier than CNNs | Matched architecture-role experiment controlling compensation, size, task and coverage | Not established; not required for the narrow algorithm claim |

If the new screen passes, the next decisive experiment is fixed-method
replication on at least two new calibration seeds and the reserved C4 sample,
followed by downstream evaluation. Historical PIQA results for another
compression recipe cannot be transferred to this candidate. If it fails, we
should not use the historical representation gain to claim the new algorithm
works, lower the gate after observing outcomes, or call the whole topic a
universal dead end.

## 8. Reproducibility and limitations

The [launch manifest](validation/results/gcp_sequential_20261122a/launch.json)
identifies the two A100 workers, exact source/data archives, tests and bounded
runtime. Private GCS backups contain endpoint tensors and raw records;
the repository contains hashes and compact reports. Each worker stops on
completion/failure and has an independent three-hour cloud limit.

This study uses calibration data and no gradient recovery; it is not data-free
compression. Zero-shot downstream prompting is a separate property. Public
development data have influenced method selection over multiple project
phases. The new C4 development set becomes development data as soon as its
outcomes are inspected. We retain unsuccessful directions and data roles so
that a final paper can distinguish discovery from confirmation.

A complete paper will require a frozen effective algorithm, suitable prior-art
comparisons, independent quality evidence and a hardware claim supported at
the level actually measured. The present draft supplies the method and audit
structure; publication readiness remains an empirical question.
