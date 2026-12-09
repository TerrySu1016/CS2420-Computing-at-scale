# Include the activation-predecode implementation control

Declared before D candidates, D quality outcomes, or predecode-control synthesis
results. The reason is circuit inspection, not selection using held-out PPL.
The original six shared-selector circuits remain in the screen. Add the two
independent-selection controls in [the protocol](../hardware/PREDECODE_CONTROL_PROTOCOL.md).

All eight circuits use the exact same floorplan dimensions and 10 ns target.
Only functionally completed, nonnegative-slack circuits without electrical
violations are eligible. Use the smaller eligible alpha=1 absolute cell area
as the common direct baseline. For k=1, allow the lower-area eligible original
or predecoded implementation; for other k use the original shared-selector
measurement. Preserve all raw measurements and selected profile provenance.

The masks, groups, LS, candidate grid, full-model KL scoring, selector storage,
three budgets and three pure/mixed restrictions are unchanged. The global
architecture pays its full area factor in every layer, including dense layers
and the output head. A hardware implementation gain does not make selection
sharing or the HSP-style allocation algorithm newly invented.
