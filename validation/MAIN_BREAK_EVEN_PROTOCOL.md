# Interpreting the frozen main costs through break-even quantities

Prepared during development, before independent construction or prediction.
This is an algebraic reporting extension, not a new method, endpoint choice,
hardware choice or statistical contrast. It leaves the frozen dispatch and
main analysis unchanged and reports every declared cost pair and workload.

For the measured standard-cell instance areas A_c, A_d and modeled cycles
C_c, C_d, the largest packed-area premium compatible with strictly lower
cost is C_d / C_c - 1. Equality is break-even, not a positive result.
The currently measured premium is A_c / A_d - 1. Both quantities refer to
the existing small-circuit/logical-schedule sensitivity, not die footprint.

If both implementations additionally execute N identical unmodeled serial
cycles on their respective platforms, and A_c > A_d, lower CC cost requires

    N < (A_d C_d - A_c C_c) / (A_c - A_d).

A nonpositive right-hand side permits no nonnegative N for a strictly
favorable result. This simple allowance does not cover asymmetric omitted
work, different overlap, added memory area, energy or a new clock period.
The record keeps its signed value so an already unfavorable endpoint is
not misrepresented as having a positive allowance.

Also report the fractional reduction in packed cell area required to reach
break-even with the current cycles and direct reference unchanged. This is
a target implied by the model, not evidence that such a circuit exists.

Run [analyze_main_break_even.py](analyze_main_break_even.py) only after the
complete main analysis. Preserve source/result hashes and every pipeline.
Quality/task gates still come from the frozen main decisions. This report
cannot promote a result that failed those gates.
