# Conditional equal-context structural controls

This implements the branch already declared in the context pilot protocol.
Run only if the complete audited pilot selects a quality-passing endpoint.
Use its exact context and update count, the same document tensor, targets,
teacher, optimizer, learning-rate schedule, precision, trainable-parameter
policy, training seed, and deployment-state checks.

Controls are graph-fine, graph-KL allocation, coupled head/FFN pruning, and
upstream-default SliceGPT at dimension 512. Restore their original initializers,
not their already recovered teacher-study endpoints. Both graph controls are
rebuilt with the original deterministic LS routine. Head and Slice initializers
are restored from verified immutable checkpoints. Compare initial PPL with the
already recorded initializer evaluations before training.

The dedicated runner copies the frozen pilot's numerical loop; an AST test
checks that only the externally fixed update limit and progress text differ
inside that loop. Topology construction, endpoint naming, initial-quality
assertions and launch records are method specific. Source and asset hashes
are frozen before any control runs. All four controls must finish, even if
an early one outperforms CC. Do not reuse an earlier corpus as an equal-text
control for the new pilot.

Raw inherited hardware fields may contain the historical single-bank area
estimate. These are provenance, not the authoritative current physical cost.
Use the separate connected-hardware and workload analyses for inference cost.
No held-out confirmation data are opened by this branch.
