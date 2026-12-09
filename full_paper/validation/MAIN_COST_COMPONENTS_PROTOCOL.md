# Ordered sensitivity decomposition of the frozen main costs

Specified while the final independent constructor is running, before main
quality or downstream predictions. This is an explanatory transformation of
the complete frozen analysis. It adds no endpoint, inference, selection rule,
hardware implementation or decision threshold.

For each declared pair, seed and workload, let a = A_CC/A_direct be the
measured standard-cell area ratio, c = C_CC/C_direct the modeled cycle ratio,
and o = C_oracle/C_direct the previously declared synthetic free-selection
ratio. The oracle also imposes the measured direct cell area. Report

    a*c - 1 = (a - 1)*c + (c - o) + (o - 1).

The three terms are an ordered counterfactual decomposition: remove the area
premium, then replace service with the frozen oracle, leaving its remaining
cost difference. They are not independently measured component areas or a
causal breakdown of runtime. Their values depend on this order. The remainder
includes every endpoint difference retained by the oracle, including graph
dimensions, arithmetic, tiling and its serial execution contract. It must not
be called a pure arithmetic penalty or a universal hardware lower bound.

The cycle-only ratio c is already a frozen secondary metric. It describes an
imposed equal-area comparison with unchanged modeled cycles. It does not
prove a realizable common platform with identical clock, memory and timing.
The measured area-times-cycle ratio a*c remains the primary cost metric.
Quality and task gates remain separate and unchanged.

[analyze_main_cost_components.py](analyze_main_cost_components.py) must run
only after the full audited main analysis. It retains all four declared pairs,
three seeds and twelve workloads (144 rows), and carries the frozen claim
decisions forward. The short report summarizes the prespecified opportunity
workload for every pair and links every row. Figures may additionally show
the cycle-only sensitivity alongside the actual and oracle costs, for all
workloads and both comparator roles. No outcome-dependent panel selection is
permitted.
