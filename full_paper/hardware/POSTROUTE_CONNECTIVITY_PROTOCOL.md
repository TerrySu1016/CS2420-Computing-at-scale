# Final-netlist connectivity certificate

The arithmetic simulations used mapped netlists before clock-tree insertion
and final hold repair. This additional check asks whether the final buffered,
resized circuit has exactly the same ideal sequential connectivity.

Read both saved netlists into Yosys JSON using the same Nangate library as
black boxes. The functional cell models already used by gate simulation
define cell behavior. Compare complete normalized model bodies, rather than
assuming that similarly named cells have identical functions. Bypass only
the exact scalar `Z=A` buffer model. A drive change is allowed only when the
complete functional model is identical.

Match sequential instances and their exact functional models. Represent their
outputs as corresponding arbitrary-state variables. Recursively intern exact
combinational expressions, then compare every primary output and every input
of every sequential cell, including clock, reset and data pins. Matching these
identities gives identical ideal traces for corresponding initial states.
Extra/missing states, unmatched functions, undriven observable nets, ambiguous
drivers and combinational cycles are not silently accepted.

This conservative check may be inconclusive for a valid algebraic rewrite or
register renaming. Such a result is not proof of an implementation fault and
must not be reported as equivalence. Independent synthetic data, clock-edge,
clock-polarity and logic-input faults must be rejected before real circuits
are checked. This is a structural certificate, not a general SAT equivalence
solver, timing simulation, metastability analysis or detailed-route signoff.
Physical timing results remain separate. No circuit implementation is changed.
