# Proposal C: four-direction decision

Retain C as the next research direction; its matched-recovery quality advantage confirms on fresh documents.

## What was completed

A: 14 complete-model evaluations across OPT-125M/350M. B: dense and four compressed OPT-1.3B evaluations, plus calibration. C: three equal 1M-token recovery runs, all three four-pass endpoints, and two stronger hardware-budget graph controls (fine-grid sensitivity and actual whole-model KL). D: nine compiled-cost choices and three fine-grid graph controls. Total: 39 audited development model records; repeated initial states and identical D choices are not independent replicates. Finally, 6 frozen models were evaluated on the new 64-document C4 set.
Eight 32-receiver circuits passed independent RTL and mapped-netlist arithmetic simulation. Seven completed global-route measurements. The predecoded direct control failed routing; the original k=8 circuit missed setup timing. Both remain visible and are excluded from eligible area profiles. The earlier tall-layout routing failure is also retained.

## Direction ranking

| Direction | Evidence | Decision |
|---|---|---|
| A: shared selection | Every tested contiguous k >= 4 loses the +10% gate in the two models. Clustering at k=8/16 helps little. Macro area is nonmonotonic and does not fall as 1/k. | Retain as a useful negative boundary; do not make strict shared selection the main method. |
| B: scale | At 1.3B both methods pass +5%; CC saves about 1.9% extra static-linear work but paired C4 development PPL-ratio intervals contain one. Eligible k=1 area overhead is about 2.1%. | Keep as external validity evidence, not evidence of a growing net benefit. |
| C: recovery | Packing/hybrid retain their quality lead after equal recovery and the stronger area-budget graph baseline; see the independent check below. No recipe meets both development +10% gates. | Best next direction, restricted to the confirmed quality claim. |
| D: global cost allocator | All three mixed solutions choose the direct architecture and exactly the pure-graph layer choices. All nine choices and three stronger graph controls are evaluated. | No new packing-method gain in this tested candidate family. |

The hybrid recipe in C is the previous tile-budget allocation followed by fixed-mask recovery. D constructs a new allocation using globally provisioned hardware area and no gradient recovery. Their outcomes answer different comparisons.

## Selected finding: equal recovery at a common hardware budget

The packing/hybrid recipes use 6,246 static-linear tiles. Charging the eligible k=1 macro area ratio 1.021059 gives cost 6377.5360. The stronger graph control receives the largest affordable grid point, 6,366 tiles (residual cost difference 0.181%). All compressed methods see the same 1,048,576 input tokens / 1,046,528 targets and exactly 256 optimizer updates. This matches data and update count, not exact training FLOPs.
The 75% label refers to decoder-block static-linear tile work: 3,888 / 5,184. Including the unchanged vocabulary matrix gives 6,246 / 7,542 = 82.8% of dense static-linear work. It is not a 25% end-to-end latency reduction. The original dense reference receives no recovery training.

| Method | WT development PPL | C4 development PPL | Fresh C4 PPL |
|---|---:|---:|---:|
| Graph, stronger area-budget control | 34.3224 | 27.0302 | 33.5865 |
| Pure CC, 1M recovery | 33.9664 | 25.8357 | 32.5245 |
| Hybrid, 1M recovery | 33.1802 | 25.7867 | 32.3284 |
| Original dense | 28.8028 | 23.2696 | 29.3844 |

The frozen primary hybrid/strong-graph PPL ratio is 0.96254, with paired 95% document interval [0.95614, 0.96867], corresponding to 3.75% lower PPL at the point estimate. This interval is conditional on one fixed calibration/training pipeline. It does not cover future random seeds or other model families.
Both area-budget graph allocators are primary superiority comparators: a quality-advantage confirmation requires beating both. The headline ratio uses the graph allocator selected by its worst-dataset development ratio; the complete confirmation table includes the alternate allocator too.
Fresh superiority confirmed: **True**. All fresh primary criteria (superiority plus +10% tolerance): **False**. All required quality gates, including both original development datasets: **False**.
Fresh hybrid/dense PPL is 1.100187, or 10.019% above dense; its interval is reported in the confirmation report. Do not round this into a +10% pass.
A lower PPL percentage is not an accuracy improvement percentage. The +10% requirement was not relaxed after seeing outcomes. The result is not a demonstrated usable 75% compression point.

## What recovery does and does not explain

At equal tiles, the graph baseline improves more in absolute PPL during recovery than CC/hybrid, but starts from a worse model and does not catch up at the tested endpoints. Thus the result is persistence of a quality lead, not faster or intrinsically superior recovery.
The four-pass extension repeats the same 1M-token corpus and is not 4M unique training tokens. It shows that extra repeated-data updates do not automatically close the quality gap to dense. Initial and fixed final states were evaluated; intermediate checkpoints were not selected.
Only retained decoder-block linear weights were trainable. Biases, normalization, embeddings and output head were frozen. The graph baseline prunes coupled FFN channels; the aggressive packing recipes can also pack attention projections. This supports a recipe-level comparison, not a same-layer causal claim about granularity alone.

## Hardware interpretation

The measured eligible independent-selection macro adds 2.106% standard-cell area relative to the strongest routed direct control. The conversion-before-selection implementation is a standard circuit transformation, not a new algebraic operation. The predecoded direct control is routing-infeasible in this flow; no area or timing is invented for it.
The common 284 by 2,216 um bank permits internal placement freedom. It is not a routed tall systolic column. All measurements use an ideal clock with its physical wires excluded; CTS, clock area/skew, detailed-route signoff, power, SRAM, input-gather scheduling, and complete-array execution remain unmeasured.
These new packed cases use alpha=2 input candidates; k denotes shared output rows, not the number of input candidates. No alpha=4/8 physical-cost conclusion is established by this screen.
Cost means measured macro area ratio times modeled static-linear tile work, including the output vocabulary matrix. It does not establish actual latency, energy, fixed-die throughput or GPU acceleration. The 350M historical frontier gains about 1.44% under this updated screen, but that reuses development quality outcomes and is not new confirmation.

## Research position and next bounded test

The useful research question is now: Does a quality advantage from flexible packing survive a fixed recovery budget and realistic execution costs? This round supports a narrow held-out quality finding, while exposing limits of strict selector sharing and globally cost-aware packing on small models.
Before calling this a publishable main result, replicate C with several calibration/training seeds and a second model; compare against a strong coupled channel/head baseline and recommended SliceGPT settings; use a new diverse recovery corpus with fixed 1M/4M/10M endpoints; evaluate downstream tasks; and validate an executable array/input schedule. Freeze the next comparison before new confirmation data. Do not repeatedly reuse this round's fresh documents for model selection.
A sensible next resource step is OPT-350M recovery on a 24 GB GPU, with all methods assigned identical tokens and endpoints. The local 6 GB GPU completed this entire screen, including OPT-1.3B calibration and inference. No rental was needed or purchased. Request a bounded rental budget only when launching the larger recovery replication; no price or completion-time quote is established here.
The original claim that Transformers are easier than CNNs remains unproven. Calibration plus LS is no-gradient compression using data, not zero-data processing. C explicitly uses gradient training. VENOM/tile-wise formats already study shared structure; HSP already contributes mixed-pruning optimization. This round establishes no new generic sparsity format or knapsack algorithm.

## Evidence map

- [All development results and curves](validation/DIRECTIONS_SCREEN_REPORT.md)
- [Stronger matched-cost recovery baseline](validation/DIRECTION_C_COST_REPORT.md)
- [Frozen fresh-document confirmation](validation/DIRECTIONS_CONFIRMATION_REPORT.md)
- [Original six hardware cases](validation/SHARED_SELECTION_HW_REPORT.md)
- [Additional circuit control and failed route](validation/PREDECODE_CONTROL_REPORT.md)
- [Cost assumptions and omitted work](validation/DIRECTIONS_COST_INTERPRETATION.md)
- [Primary-literature boundaries](validation/literature/directions_screen_boundaries.md)
- [Machine-readable decision and provenance](validation/results/directions_final_decision.json)
