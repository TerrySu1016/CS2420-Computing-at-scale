# Activation routing is also prior art

Checked 2026-11-10 against the primary arXiv HTML, Sections 2.3, 3.1--3.2
and 4--5: Madhyastha et al., [To 2:4 Sparsity and Beyond: Neuron-level
Activation Function to Accelerate LLM Pre-Training](https://arxiv.org/html/2602.06183v1).

The paper combines weight sparsity with activation sparsity, clusters FFN
columns, routes tokens to neuron groups and places similarly routed tokens
together for V:N:M execution. It explicitly considers routing and permutation
overheads. Experiments involve Llama variants and sparse/dense pretraining
phases; reported end-to-end speedups are estimates informed by microbenchmarks
and roofline analysis.

This is distinct from our frozen post-training weight supports and measured
connected systolic macro. Nevertheless, token grouping, shared activation
candidates, routing-based sparse execution and including conversion overhead
cannot be proposed as broadly new. The occupancy audit is a measurement of
our particular supports, not a replacement for this work or a claim of a new
sparse format. No implementation or result from this paper was reproduced.
