# Primary-source check for the scale continuation

Inspected 2026-11-21. These observations constrain claims; they do not change
the sealed experiment protocols or turn a control into a new algorithm.

- [SparseGPT, ICML 2023](https://proceedings.mlr.press/v202/frantar23a/frantar23a.pdf):
  the introduction explicitly reports greater compressibility in larger models.
  Fixed-mask least-squares reconstruction is part of its formulation. Neither
  LS compensation nor a favorable parameter-scale association alone is novel.
- [D2Prune, arXiv v1](https://arxiv.org/html/2601.09176v1): its method combines
  weight/activation perturbation modeling and attention-aware Q/K/V update
  choices. This is relevant prior art for distribution-aware compensation.
  Table 1 places its “3:4” in the high-sparsity regime. The
  [official implementation at inspected commit](https://github.com/cquxl/D2Prune/blob/3a280aa3fc707a4cc0adabb8aa774152aec07337/prune/sparsegpt/sparsegpt.py)
  selects `prune_n` entries per `prune_m` and zeros those entries. Our present
  convention **retains three of four**, while that setting **zeros three of
  four**. Its published table is not a matched numerical baseline. The AAAI
  download was inaccessible; the accessible author arXiv version was read.
- The [previous primary-source audit](../novelty_reopen/PRIOR_ART_UPDATE.md)
  already identifies Hubara et al.'s multiplexer bound. A two-choice lane or
  deletion-index encoding must not be presented as a new sparse format.

The current evidence can support a narrower systems question: how much quality
does an established one-shot CC construction retain relative to a compensated,
coupled structural control at equal executable matrix-tile work, and is that
margin large enough to pay for input delivery? It still needs method-specific
strong baselines, independent confirmation and a complete cost model. These
papers have not been reproduced under our protocol. No broad novelty or
absence-of-prior-art claim is established by this search.
