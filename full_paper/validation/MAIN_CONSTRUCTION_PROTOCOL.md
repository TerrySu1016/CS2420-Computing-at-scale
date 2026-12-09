# Prepared fresh-calibration construction path

This is an implementation specification, not the final choice of method,
budget, controls or recovery. No final launch has been sealed and this path
has not opened calibration seeds 5/6/7. The current GPU queue stays serialized.

[prepare_main_moments.py](prepare_main_moments.py) collects pristine-model
uncentered input moments one block at a time. Existing tiny-OPT tests cover
both pre-LN and post-LN models, unequal embedding widths, hook cleanup and
agreement with direct full-model hooks. No compressed predecessor is used to
collect a later block's calibration moments.

[main_construction.py](main_construction.py) composes the existing numerical
functions. It preserves the four-document dense-teacher KL proxy, the original
model-specific half-compression sensitivity solve, staged integer CC allocation,
full fine FFN grid, compensated coupled head candidates and shared DP solver.
The batch support option still uses the existing OBS initialization plus
exactly two fits. It does not redesign groups or allocations from held-out
outcomes. No support-cleanup cost is claimed for an endpoint that has not been
deployed and reevaluated in that compact shape.

[build_main_initializers.py](build_main_initializers.py) requires a frozen main
launch and its completed moment receipts. A model/seed scores the union of its
declared initializer needs once, and all its budget points reuse that table.
Each initializer has a separate preserved receipt and endpoint. A recovered
design's initializer is marked `recipe_complete=false`; it cannot enter final
evaluation until its exact frozen recovery budget has completed. Zero-update
designs can use the initializer itself as the final endpoint.

This path currently supports score/LS CC, batch-OBS CC, quadratic FFN allocation,
fine-grid FFN allocation and the head/FFN grid on OPT-125M and OPT-350M. It does
not silently substitute this constructor for SliceGPT or for a new recovery
implementation. Those branches require their separately pinned code and
complete receipts if selected in the final endpoint family.

Before freezing and using this refactoring, audit historical allocation parity
and replay representative existing development operators/endpoints. Reusing
well-tested component functions does not by itself validate the new orchestration.
Any discrepancy must be resolved on development data before new calibration
construction. Syntax compilation and launch-guard tests are not a model-quality
validation or a claim that the entire final pipeline has run.
