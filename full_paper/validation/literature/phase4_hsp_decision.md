# HSP overlap decision before mixed-allocation implementation

Read 9 November 2026: [HSP v1](https://arxiv.org/html/2610.15781v1), sections 3–4 and appendices B–C; [author project page](https://cameronbarker.me/publications/hsp/).

HSP already chooses between independent fine-grained masks and coupled head/channel pruning under a common deployment budget. It constructs candidates first, then selects one per sublayer through a multiple-choice knapsack solver. Its latency model uses measured operation profiles and includes fixed cost outside the search space. Thus, “choose channel deletion or fine sparsity per layer” substantially overlaps with HSP.

The inspected candidate set names dense, unstructured, 2:4, rectangular blocks and coupled head/channel removal. It does not specify row-dependent column-combining cells, alpha-way input selection or systolic input-network synthesis. This bounded observation does not prove novelty across all literature or rule out expressing CC as another candidate in HSP's framework.

**Decision:** implement an explicitly credited HSP-style adaptation that adds compensated CC and measured interface costs. Compare with the same solver restricted to pure coarse or pure CC choices. Claim a useful hardware-specific result only if data support it; do not claim the generic mixed allocator or dynamic programming as new.

The project page currently says pruning/kernel code is “Coming soon.” No official HSP code reproduction is claimed.
