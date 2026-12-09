# Reserved-document confirmation

Selected direction: **C: fixed-mask limited recovery, hybrid packing recipe**. A loses too much quality; B shows no robust larger-model quality or net cost advantage; D chooses pure graph at every screened cost. C retains the clearest quality advantage after matched recovery and the stronger area-budget graph control. One-pass hybrid has the best worst-dataset development ratio among the tested recovery candidates. It remains a candidate research direction, not a successful +10% deployment result.

The candidate, comparator, cost assumptions and primary comparison were frozen after the complete four-direction development screen and before this document evaluation.
The 64 C4 documents are disjoint from known calibration, recovery, development and previous confirmation documents by document ID and full-text hash. This is not a semantic near-duplicate audit.

| Frozen model | Fresh C4 PPL |
|---|---:|
| dense | 29.38442 |
| hybrid_1m | 32.32836 |
| graph_area_1m | 33.58649 |
| graph_area_alternate_1m | 33.56519 |
| graph_tiles_1m | 34.60029 |
| cc_1m | 32.52454 |

| Comparison | Primary | PPL ratio | Frozen ratio limit | Paired 95% document CI | All pipeline point ratios below limit |
|---|---|---:|---:|---|---|
| hybrid vs area-budget graph, both 1M | True | 0.96254 | 1.00000 | [0.95614, 0.96867] | True |
| hybrid vs original dense, +10% fresh-C4 tolerance | True | 1.10019 | 1.10000 | [1.08931, 1.11223] | False |
| hybrid vs equal-tile graph, both 1M | False | 0.93434 | 1.00000 | [0.92419, 0.94365] | True |
| pure CC vs area-budget graph, both 1M | False | 0.96838 | 1.00000 | [0.96049, 0.97594] | True |
| hybrid vs pure CC, both 1M | False | 0.99397 | 1.00000 | [0.99140, 0.99670] | True |
| hybrid vs alternate area-budget graph, both 1M | True | 0.96315 | 1.00000 | [0.95481, 0.97078] | True |

Ratios below one favor the candidate. Intervals use paired documents and average fixed-pipeline NLL differences before resampling; models or repeated seeds are not treated as independent documents.
Only the predeclared primary criterion or criteria constitute confirmation; every declared primary criterion must pass. A limit of 1 tests an improvement; a larger frozen ratio limit is a quality tolerance. Other comparisons provide context. These intervals do not establish performance on other model families, future calibration seeds or real hardware.
Fresh C4 is the independent quality check. WT results in the development report were consulted during direction selection and remain development evidence.
Original development quality gate (both datasets within +10%): False. Usable 75% result under all declared gates: False.
A passing fresh-document comparison does not erase a failed development quality gate. A passing quality result must still be interpreted under the measured macro and execution-cost assumptions in the hardware report; it is not measured model acceleration.

[Frozen comparison](directions_confirmation_launch.json) | [Machine-readable statistics](results/directions_confirmation_summary.json) | [Full development screen](DIRECTIONS_SCREEN_REPORT.md)
