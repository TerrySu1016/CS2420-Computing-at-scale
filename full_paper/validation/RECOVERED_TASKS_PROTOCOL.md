# Full downstream evaluation of a frozen recovered endpoint

No task evaluation is launched by creating this protocol or runner. An explicit
immutable launch must first identify each endpoint, base model, topology,
compression seed, training budget, source and asset hashes, and whether this
is development or independent confirmation. Recipe selection must be complete
before reading its downstream scores. The runner refuses an unfrozen launch.

Use the existing pinned lm-eval 0.4.4 tasks and datasets: all 1,838 PIQA,
10,042 HellaSwag and 2,376 ARC-Easy examples. Preserve exact upstream prompts,
zero few-shot examples, FP16 eager inference, max length 2048, batch size 4,
and no added BOS token. Verify the actual evaluation-document hashes against
the existing task manifest, not just dataset names or sample counts.

Predeclare PIQA raw accuracy, HellaSwag normalized accuracy, and ARC-Easy
normalized accuracy as the task-specific primary metrics. Retain both raw
and normalized metrics wherever defined, and every example's responses and
scores for paired analysis. No sample limit, changed prompt, cherry-picked
task subset, or post-hoc choice between raw and normalized accuracy is allowed.
The final confirmation launch must separately state its primary comparison,
uncertainty procedure, noninferiority margin if used, and multiplicity rule.

Restore graph/head dimensions physically from the saved decoder state.
SliceGPT requires its full original sliced initializer to reconstruct all
non-decoder transforms before applying recovered decoder weights. For CC,
verify supports against its original group/mask checkpoint when available.
The frozen base model supplies unchanged embeddings, output head and other
frozen assets. Incomplete or failed runs are preserved under distinct records.

The original task examples have already been used in development elsewhere
in this project. New recipe scores are not new unseen benchmark datasets.
Independent compression seeds and the reserved C4 confirmation are separate
evidence. A downstream win alone cannot establish a hardware benefit.
