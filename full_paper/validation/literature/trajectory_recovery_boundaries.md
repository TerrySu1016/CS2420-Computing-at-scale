# Literature boundaries for trajectory-aware compensation

Checked against primary method text on 2026-11-10. These are comparisons of
formulations, not replications of the authors' reported model scores.

| Work | What was checked | Consequence for this project |
|---|---|---|
| [FLAP, AAAI 2024](https://ojs.aaai.org/index.php/AAAI/article/view/28960) | The locally preserved primary text, bias-compensation section: represent the removed contribution through mean activations and a bias update. The publisher page blocked a fresh automated fetch. | Mean correction is a control. It is not a new CC contribution. |
| [GRAIL, PMLR 328, 2026](https://proceedings.mlr.press/v328/tang26a.html) | Full PDF Sections 3.1-3.2: ridge reconstruction of hidden channels merged into the consumer, coupled producer narrowing, and recalibration on already compressed prefixes for decoder LLMs. The objective regularizes the new consumer toward zero; our tested affine fit regularizes toward a specified anchor. | Consumer LS, coupled FFN recovery and sequential recalibration have direct prior art. Different anchoring and row-specific CC masks do not by themselves establish a new recovery principle. |
| [Shin et al., EMNLP 2024](https://aclanthology.org/2024.emnlp-main.68/) | Sections 2 and 3.2: fixed-mask block reconstruction uses gradients; dense global propagation and overlapping cross-block fitting modify its target/context. Smaller reconstruction error can coexist with worse PPL or downstream performance, particularly after more aggressive reconstruction. | Evaluate full-model quality on separate text. Our closed-form FC2-only fit is a restricted experiment, not a reproduction of their multi-parameter gradient method. Their overfitting explanation is not automatically the explanation for our failures. |
| [LaCo, ACL 2026](https://aclanthology.org/2026.acl-long.1342.pdf) | Section 3.2 and Algorithm 1: sequential fixed-mask gradient updates; separate dense and student states; the corrected student output becomes the next input. Equation 9's accompanying prose describes a same-input dense target, whereas Algorithm 1 explicitly maintains separate trajectories. | Teacher-block alignment and forward sequential recovery are prior ideas. Our experiment follows the separate-trajectory construction but solves only an affine consumer analytically. This computational restriction needs empirical value; it is not evidence of standalone novelty. |

GRAIL PDF retrieved from the publisher's linked
[repository asset](https://raw.githubusercontent.com/mlresearch/v328/main/assets/tang26a/tang26a.pdf):
SHA-256 `321709f01d8e14792cf865ddc062e64c399d9c5f6b4e474ba13add11e4fe5267`.
It was read locally, including the reconstruction equations, rather than inferred
from a search snippet. Full papers are retained in the local cache as needed;
this note records only short summaries and source links.

## Result-independent novelty assessment

The empirical question is whether fixed CC support leaves enough useful freedom
in a terminal FFN projection to repair upstream errors cheaply, without changing
the deployed format. Neither least squares nor matching a teacher is new.
An advantage would require a strong equally recovered pruning baseline and
explicit hardware accounting. A negative screen should terminate this recipe,
not be relabeled as a new compensation algorithm.

The separate FFN-redistribution screen changes where the fixed work budget is
spent. FFN pruning, N:M patterns, RIA grouping and sensitivity allocation also
have prior art; see the [selection audit](./cheap_selection_novelty.md) and
[earlier allocation boundaries](./phase4_novelty_boundaries.md). An improved
allocation would first be useful experimental correction, not a novelty claim.
