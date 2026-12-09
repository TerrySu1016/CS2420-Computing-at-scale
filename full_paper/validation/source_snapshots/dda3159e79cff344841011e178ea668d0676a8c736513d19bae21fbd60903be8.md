# Strong structural controls and final-query prefill accounting

Declared before computing this extension. Reuse the frozen OPT-125M CC and
two FFN graph layouts, the coupled head/FFN initializer, and upstream-default
SliceGPT-512. Include all ordinary linear operators, both SliceGPT shortcut
transforms per block, and the actual vocabulary output shape. Embedding table
lookups are not GEMMs. A shortcut stored as X @ Q has logical weight shape
Q-transpose, not Q. In particular, the final [512,768] MLP shortcut outputs
768 channels. SliceGPT's final output and vocabulary head remain full width
in this configuration. Do not substitute a fictitious 512-wide output head.

Use the same existing greedy/periodic input scheduler, serial preload, ports,
and row-cluster options K=1/4/8 for every method. A closed-form uniform-arity
implementation is checked against the original event scheduler; it is a
computational shortcut, not a new policy. Verify all previous K=1 linear costs
and input volumes before comparison. Row clustering changes only fill latency;
it does not change configuration or input volumes.

Evaluate both the prior prefill convention (only final vocabulary projection
and any project_out use the last token) and an explicitly optimized convention:
in the final decoder block, retain full-prompt K/V projection and cache, but
compute only the last Q, attention product/output, FFN and residual shortcut.
All earlier blocks still process the full prompt. A complete KV cache and
identical next-token behavior must be validated on tiny real OPT pre-LN,
post-LN, compact-head, and SliceGPT models, including padding. This is ordinary
dead-computation elimination and is available to all methods.

Count QK/AV products per remaining head with the same unfused full-square
attention assumption, except for the final-query optimization. Record KV word
volume separately; do not pretend its storage or bandwidth is implemented by
the PE macro. Decode uses a single query and therefore receives no further
benefit from this final-query rule.

Also apply the final-query convention to the existing OPT-350M quality-passing
layouts for all three development seeds, taking maximum cost only after
seed-specific corrections. These are modeled execution costs, not new quality
results. The 125M controls have different quality and have not all passed the
gate. No equal-quality or net accelerator claim follows from this table alone.
Nonlinear work, output buffering, SRAM/banking, global routing and controller
costs remain outside the current model.
