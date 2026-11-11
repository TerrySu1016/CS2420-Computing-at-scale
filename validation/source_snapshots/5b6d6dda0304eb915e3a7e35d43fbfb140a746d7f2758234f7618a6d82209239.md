# Historical-document identity correction before moderate 125M execution

The CPU-only parent-source audit found that the historical `PHASE4_PLAN.md`
digest differs from the current living document. Its archived source snapshot
matches the exact hash stored by all three original experiments. All other
checked numerical source files still match. No new 125M model was constructed
or evaluated before detecting this discrepancy.

Preserve the first launch, runner, waiting-queue source and the failed
current-document audit. Stop only that waiting queue. Version 2 changes the
parent-history check: the one historical Markdown file is checked against its
content-addressed original snapshot, while all numerical source identities
must still match current files. Record both current and historical hashes.
The extension does not relax model, moment, support, grouping or execution
code checks. The algorithm, 0.82 budget, three seeds, timing and quality
decisions remain exactly as previously declared.

Version 2 receives its own launch hash, log directory and preserved source
snapshot. It writes the planned quality ledger, which does not yet exist.
The first queue produced zero quality observations; this is a provenance
preflight correction, not another experimental replicate.

[CPU audit](results/moderate_transfer_parent_source_audit.json) |
[Queue transition](results/opt125_moderate_queue_transition.json) |
[Original protocol](OPT125_MODERATE_BATCH_PROTOCOL.md)
