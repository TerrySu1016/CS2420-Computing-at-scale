# Recount live input service after recovery

The initializer-only input lower bound must not assume that exact numerical
zeros survive gradient updates. After the frozen four-arm teacher study
finishes, audit both saved CC trajectories (KL and no-dropout CE) at 256 and
1024 updates. Read only committed ledger endpoints with verified hashes.

Reuse the frozen CC group partition, but count actual nonzero deployed FP16
weights in every 128-row tile of every linear operator. Include the unchanged
vocabulary head. Verify fixed supports against the parent keep masks. Count
stored packed values separately from nonzeros. No PPL evaluations, model
selection, confirmation data or optimizer changes occur in this audit.

Under serial weight/input delivery, no cross-row-tile multicast, and the
fixed packed-value format, the optimistic lower bound remains
`ceil(T * live_input_words_per_token / B) + ceil(stored_weights / 128)`.
Drop all metadata, fill/drain and per-tile rounding. Compare against both
previously constructed FFN graph schedules, including their nonuniform issue
option. This is a fixed-layout linear-kernel bound, not equal-quality proof
or complete-model acceleration. Recovery quality gates remain independent.
