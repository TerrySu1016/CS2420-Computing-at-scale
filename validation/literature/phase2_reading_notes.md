# Phase 2 primary-source reading

## FLAP (arXiv v1, 19 December 2023)

Yongqi An, Xu Zhao, Tao Yu, Ming Tang and Jinqiao Wang. *Fluctuation-based Adaptive Structured Pruning for Large Language Models*. Accessed primary HTML: https://arxiv.org/html/2312.11983 . The page explicitly identifies v1. Read the methodology and experimental/ablation sections. Final-version reconciliation remains pending.

Relevant prior claims: Eq. 4 replaces a removed channel contribution by its calibration mean through bias compensation. Eq. 5 weights channel fluctuation/variance by column weight energy. Eq. 6 standardizes scores across layers/modules for global structure selection. Both adaptive allocation and mean/bias recovery without retraining already have direct prior work. A mean-compensation experiment here would be a baseline/adaptation, not an original contribution. FLAP removes channels jointly (including upstream rows as needed), whereas our row-dependent one-survivor groups preserve the input channels and require selection hardware. They are different deployment constraints.

The inspected v1 describes LLaMA-family experiments and WikiText2 validation. Its numerical results must not be mixed with our OPT-125M test or validation protocols.
