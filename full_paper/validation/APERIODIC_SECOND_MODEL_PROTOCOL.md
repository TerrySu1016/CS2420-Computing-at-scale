# Nonuniform issue on the existing same-quality 350M comparison

The first-model experiment reduced some CC schedule costs but did not make
its 128-word-port case beat the equally scheduled graph control. Test transfer
on the already measured +10% quality frontier: CC at retention 0.90 and
graph at 0.935, all original development seeds 0/1/2, with dense as fallback.
No new quality is measured or used to tune the scheduler.

Reconstruct the 72 compressed FC2 supports and require exact recorded mask
hashes. Save arity layouts for future scheduling analyses. Apply the same
greedy-plus-periodic fallback and calendar preload charge to every method.
Verify the reconstructed periodic totals against the previous complete
350M schedule records before comparing the new totals.

Sweep 1/128/2048 tokens and 64/128/256 input words per cycle. Also report
prefill/decode with full unfused QK/AV products and sixteen heads per layer.
Apply the new scheduler to those dense matrix products as well. Compare
worst seed costs among these fixed, quality-passing points.

For prefill, both the vocabulary projection and OPT-350M's final `project_out`
need only the last token when only the next-token distribution is requested.
The earlier generation analysis optimized vocabulary frequency only. Report
both periodic and nonuniform costs with this additional common correction,
so a head-frequency change is not attributed to the scheduling heuristic.
`project_in` is still needed for every token. Decode already uses one token.

Positive area-times-clock allowance remains a conditional budget, not an
acceleration measurement. The existing small-macro result omits the new
calendar/address controller. Memory banking, off-chip transfers, norms,
softmax, activation functions and any global array costs remain outside the
logical model. This analysis is not fresh statistical confirmation.
