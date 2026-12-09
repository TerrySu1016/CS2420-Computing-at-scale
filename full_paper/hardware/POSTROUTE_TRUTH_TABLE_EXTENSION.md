# Cell-model normalization extension

The first direct circuit has an inconclusive textual-body certificate: all
332 outputs, all sequential cell identities and all clocks agree, but 63 data
inputs have different interned expressions. The preserved diagnostic shows
that several Nangate drive variants express the same logic using different
internal wires and redundant inversions. Equal text is too restrictive.

Normalize combinational cells by exhaustive scalar **four-state** truth tables
over every input combination (0, 1, X, Z), at most six inputs. Parse only the
generated model's scalar assignments, bitwise operators and conditional
expression. Unknown syntax fails. Retain exact sequential-model bodies and
instance identities. Keep the original connectivity checker and its exact
Z=A bypass rule; no circuit or acceptance comparison is changed.

The extension must accept equivalent intermediate-wire/drive rewrites and
continue to reject injected logic faults. It must distinguish expressions
equal only in Boolean logic, such as a conditional mux versus an AND/OR mux
with an unknown select. The original inconclusive certificate is retained.
Reuse Yosys JSON only from the same saved netlist hashes; record its identity.
This remains ideal connectivity equivalence, separate from physical timing.
