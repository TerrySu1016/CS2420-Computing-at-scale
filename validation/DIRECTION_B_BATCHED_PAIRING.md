# Batched pair scoring before the B quality screen

The generic official RIA alpha=2 assignment took 173.71 + 159.69 seconds on
OPT-1.3B layer 0. Its pair objective is exactly the sum, over output rows, of
the larger of the two input scores. A direct batched maximum computes the same
objective without generic N:M index, sort and mask temporaries.

Six random CPU cases passed an independent scalar score oracle and a literal
sort-based two-round assignment implementation; two constant/tie cases also
matched. On the actual completed OPT-1.3B layer 0, all 4,096 ordered pairs match
the official result. The batched measurement took 100.90 seconds while sharing
the GPU with the original calibration job. This is evidence of lower execution
cost for this case, not an isolated speed benchmark or a model-quality gain.

Floating-point reduction order differs. The implementation uses the same
mathematical pair objective and two assignment rounds, but it does not promise
bitwise scores or identical tied assignments on all future matrices. Describe
it as batched RIA-style alpha=2 LSA. It is not a new research algorithm.

No B model-quality result existed before the change. The unfinished generic
calibration is cancelled with its log and partial cache retained. A new cache
is generated for all 24 layers with the batched implementation. Model weights,
calibration tokens, LS, sensitivity scoring, budgets, baselines and evaluation
sets remain unchanged. This supersedes the uncompleted B v2 execution.
