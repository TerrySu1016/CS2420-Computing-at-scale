# Claim-to-evidence map for the current paper candidate

Living audit, 11 November 2026 (UTC). The independent main campaign and CPU
stored-evidence replay are complete. Completion does not imply superiority.

| Candidate claim | Evidence available | Current admissible wording / remaining condition |
|---|---|---|
| Analytical compensation helps fixed-support CC. | [Same-mask local and full-model controls](PHASE2_REPORT.md), including mean-only and affine variants. | Supported for the tested models/supports. It is established regression, not an original algorithm or a guarantee under distribution shift. |
| Transformers uniquely permit no-retraining recovery. | [Role-controlled ConvNeXt/DeiT experiment](PHASE2_REPORT.md), 8,000 evaluation images. Both improve with LS. | Rejected as a categorical claim. These checkpoints and unequal whole-model pruning fractions cannot rank entire architecture families. |
| Transformer CC is zero-data compression. | Every construction uses calibration moments and changed surviving weights. | Incorrect. Use “calibration-based post-training compression without gradient recovery” where applicable. Recovered endpoints use gradients and teacher data. |
| The cheap batch support rule improves preprocessing efficiency. | [Cheap-selection comparison](CHEAP_SELECTION_REPORT.md), costly alternatives and all variants retained. | A bounded empirical tradeoff is supported. OBS, support exchanges and exact refits have direct prior art. |
| Recovered CC is superior to strong structural pruning. | [Complete six-arm equal-recovery comparison](TEACHER_STRONG_CONTROLS_REPORT.md). | Not supported at the tested 125M aggressive budget. At 4M tokens CC and head/FFN pruning exchange dataset rankings; CC fails the +10% quality limit. |
| Long context fixes the aggressive-budget failure. | [Completed matched-text pilot](CONTEXT_RECOVERY_REPORT.md): long 4M-token endpoint WT 31.60261, C4 24.97950; [complete four-control audit](CONTEXT_STRONG_CONTROLS_REPORT.md): head/FFN 31.49644 / 25.29926. | Both pass +10%; the dataset rankings exchange. CC fails strict two-dataset dominance and its geometric-mean advantage is below 2%. All controls completed; SliceGPT fails both limits at the tested width. This is development evidence, not an independent win. |
| Small selection-sharing blocks retain the original quality advantage. | [Selection and occupancy audit](SELECTION_OCCUPANCY_REPORT.md) linked to the original k sweep. | Not supported by these k>=4 masks. The lossless broadcast implementation is a different experiment and does not inherit this quality loss. |
| Fewer stored columns imply proportionally less input traffic. | [252 mask checks](SELECTION_OCCUPANCY_REPORT.md), [recovered support recount](results/recovered_input_bound.json). | Incorrect in general. Multiple live candidates can remain necessary across a row tile. The numerical bound is scoped to serial preload and the stated non-multicast interface. |
| The original connected CC macro pays for itself. | [Repaired connected implementation](CONNECTED_TILE_REPORT.md), [corrected generation accounting](STRONG_CONTROL_SCHEDULE_REPORT.md). | Not on the old 350M quality frontier under the stated area-times-cycles sensitivity: 3.8666% measured area premium exceeds the maximum robust 3.338% cycle allowance. |
| Shared broadcast / predecode makes CC favorable. | [Six-circuit broadcast frontier](BROADCAST_FRONTIER_REPORT.md), [completed ten-circuit frontier](IMPLEMENTATION_FRONTIER_REPORT.md), [complete refined boundary](REFINED_DEVELOPMENT_FRONTIER_REPORT.md), [certified final netlists](results/certified_hardware_catalog.json). | The old FFN-only favorable cases disappear with coupled head/FFN controls. After all lower CC budgets and fine structural controls, the selected development families lose on every seed in all 24 model/workload cases. Both platforms choose their own eligible circuit. Independent confirmation is complete; all 144 actual cost ratios exceed one, with quality qualifications detailed in the main rows below. |
| A larger model makes CC reliably better. | [Historical OPT-1.3B screen](DIRECTIONS_SCREEN_REPORT.md) and [corrected execution analysis](SCALE13_EXECUTION_REPORT.md), two budgets and one seed. | Both methods pass quality; the small C4 advantage has an interval containing no difference. All 12 completed-circuit cost-frontier ratios exceed one (best 1.017931). This is a bounded development result, not a scaling law or a universal exclusion. |
| Cheap selection moves the moderate-budget quality frontier on both models. | [350M batch results](results/opt350_batch_transfer.jsonl), [125M batch results](results/opt125_moderate_batch.jsonl), [complete lower-budget grid](REFINED_DEVELOPMENT_FRONTIER_REPORT.md). | All three development seeds pass both limits at 0.875 on 350M and 0.82 on 125M. Every tested lower budget fails the all-seed rule, including 350M 0.85 because seed 2 fails WikiText. The fixed CC families now pass all main PPL limits on fresh seeds 5/6/7; a hardware win is not established. |
| Removing unused candidate inputs rescues the current batch endpoints. | [Exact selected-input service audit](results/unused_candidate_service.json). | Not supported for the original batch families: all three 350M endpoints omit zero candidates; the largest 125M cycle reduction is only 0.05545%. Original metadata preload remains charged. This is a fixed-mask service sensitivity, not a new measured whole-chip design. |
| A cheaper selector alone must make the current 350M batch endpoint win. | [Original free-service oracle](PERFECT_SERVICE_DEVELOPMENT_REPORT.md), [complete refined sensitivity](results/refined_service_sensitivities.json). | Not at the selected measured direct cell area: the 0.875 family loses on every seed in all twelve workloads even with free selection and metadata. The 125M 0.82 family loses on every seed in nine of twelve. All lower CC endpoints are retained, including quality failures. These are fixed-endpoint, direct-area, serial-contract sensitivities, not global circuit lower bounds. The main 350M primary pair also loses under its oracle in all twelve workloads while meeting PPL limits. Secondary short-prefill oracle cases are favorable; a universal exclusion is not supported. |
| A compensation-aware survivor rule fixes the 350M 87.5% development failure. | [Complete diagonal-OBS transfer](OPT350_CHEAP_TRANSFER_REPORT.md): all three seeds, fixed allocation/groups/LS, no gradients. | Supported on this development family: every WT/C4 value improves over original score selection, and all seeds pass +10%. Stronger structural costs and independent calibration are now complete for the selected batch recipe; no actual cost win results. OBS/LS is established prior art. |
| There is a paper-level accelerator win. | [Complete independent report](MAIN_CONFIRMATION_REPORT.md), [CPU replay](results/main_artifact_reproduction.json). | Not established after the full campaign. All 144 actual cost ratios exceed one; primary and secondary quality qualifications remain distinct. The admissible contribution is a scoped feasibility boundary. |
| An unfavorable result excludes every Transformer CC recipe. | [Declared numerical construction](main_construction.py), [125M staged allocator](../ccpack/frontier.py), [350M staged allocator](run_opt350.py). | Incorrect. The selected 350M recipe compresses FC2 only; 125M also reaches Q/K/output. FC1 and V stay dense, whereas the structural control can compact coupled FFN and attention dimensions. A different packing coverage or allocation is outside this confirmation. |


## Completed independent claim map

| Claim | Main evidence | Admissible conclusion |
|---|---|---|
| The fixed no-gradient CC recipe transfers its PPL tolerance. | Six new CC pipelines, three PPL datasets, adjusted reserved-document intervals. | Supported on the two specified OPT models at 0.82 / 0.875. It does not establish all downstream-task criteria at 350M. |
| CC is more accurate than its primary structural comparator. | 125M C4 ratio 0.994520 [0.990269, 0.998348]; 350M 1.003250 [0.996938, 1.008258]. | Small 125M reserved-C4 superiority is confirmed. It does not transfer to 350M; the 125M primary direct control also fails one official-C4 point. |
| Primary 125M gives a fully matched-quality negative cost case. | Direct seed 5 official-C4 ratio 1.104025. | Not admissible. Preserve the raw cost comparison and its failed quality qualification. |
| Primary 350M is more expensive at matched PPL. | Both families pass all PPL criteria; actual cost 1.032818?1.035611 at prefill 128 / B=256, and above one everywhere. | Supported under the stated cross-scale metric. Some task intervals are inconclusive, so keep the PPL-only qualification. |
| A quality- and task-compatible comparison is still unfavorable. | Prespecified secondary 125M pair passes every PPL/task gate; cost 1.009137?1.011628 at the opportunity workload, above one in all twelve workloads. | Supported as a secondary result. It does not replace the primary comparator or certify a globally optimal budget. |
| All downstream noninferiority checks pass. | All 30 per-pipeline point gates pass; 24 adjusted interval gates pass and 6 cross the margin. | Incorrect. The six are inconclusive, not demonstrated losses exceeding two percentage points. |
| A concrete circuit target follows from the result. | Secondary 125M cycle ratio 0.985529?0.987962; current cell premium 2.395448%. | At unchanged cycles, an all-pipeline win in that workload needs less than 1.218% cell-area premium, corresponding to more than 1.149% reduction of the current packed cell area. This is not an achieved implementation. |
| The recorded main analysis is reproducible without a GPU. | [CPU replay](results/main_artifact_reproduction.json): 60 raw records, 40 contrasts, 144 cost ratios, finite task samples. | Stored-evidence replay passed. New predictions, clean-machine environment installation and physical-flow reproduction are separate, unproven levels. |

## Interpretation of the completed result

A reproducible feasibility boundary can be valuable whether its sign is
positive or negative: how much quality improvement does independent input
selection buy, and when does it outweigh connected hardware and service cost?
The completed study supplies both strong controls and new construction data,
with the primary-control failure and downstream uncertainty stated explicitly.
A list of exploratory improvements alone would not supply that evidence.

An 8-by-4 physical macro joined to a 128-by-128 logical execution model is a
scaling sensitivity. Do not write measured whole-chip speedup, energy saving
or equal-area throughput. Current omissions and alternatives are explicit in
the [execution interpretation](EXECUTION_BOUNDARY_ANALYSIS.md) and
[current prior-art boundary](literature/current_execution_prior_boundary.md).

All ten physical runs share the same outer die boundary. The reported area
is the post-repair sum of standard-cell instances, not minimized macro or
die footprint. See the [exact field definition](PHYSICAL_AREA_DEFINITION.md).

GPU PPL uses PyTorch's FP16 deployment operators. The RTL oracle checks ordered
FP16-input/FP32 fused accumulation and forwarding, including exceptional IEEE
values, at the connected tile. This is not a full-model bitwise equivalence
certificate for GPU reduction order versus a physical array's reduction order.
Keep that numerical mapping limitation with any quality/cost interpretation.

For publication-facing claims, record the scope alongside the number: model
checkpoint, precision, quality tolerance, calibration/recovery protocol, seed
family, task, input service, geometry, physical flow, and omitted components.
