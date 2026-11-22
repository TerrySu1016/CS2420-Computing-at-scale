# Storage-only continuation

The initial FC2 whole-model run failed while writing OPT-350M coded layer 17
because the D: volume ran out of space. The failed result and partial file are
preserved. Dense and ordinary-control evaluations for both models, all OPT-125M
evaluations, and successful coded OPT-350M layers 0–16 remain valid.

Verify and reload every completed endpoint; fit only layers whose checkpoint
was not completed (17–22), and reuse the already validated local endpoint for
layer 23. Write new checkpoints under the task cache on C: (approximately
144 GB was free when inspected). Evaluate only the missing OPT-350M coded model.
No method, seed, data, threshold, precision or cost assumption changes.

Produce `whole_completed.json` as a separate integrated result pointing to the
failed-attempt hash and continuation launch. Keep `whole_result.json` unchanged.
The following all-linear stage also writes its large checkpoints to C:.
