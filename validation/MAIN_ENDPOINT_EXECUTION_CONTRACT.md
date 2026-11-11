# Execution contract for final endpoints

These runners are prepared before the final recipe is selected. They do not
open held-out tokens or start a model run during import, compilation or unit
tests. No main-confirmation launch currently exists.

The final `main_confirmation_launch.json` must freeze models, seeds 5/6/7,
complete endpoint designs, numerical method and recovery rules, primary
contrasts/families, quality threshold, downstream metrics and workload/cost
choices. A separate endpoint evaluation launch may subsequently add artifact
paths/hashes and completed construction receipts. It must reproduce the full
frozen set of endpoint designs exactly. Every non-dense receipt must be
completed, match the original design and parent launch hash, and identify the
exact endpoint. All endpoints must exist before the evaluation set opens.

[prepare_main_evaluation.py](prepare_main_evaluation.py) prepares that derived
launch without reading quality scores. It checks the declared seed coverage
of every method/budget family, rather than trusting the top-level seed list.
It also requires one dense reference per model, all completed receipts and
all endpoint hashes. The current constructor/sealer supports standard OPT
initializers with zero gradient-recovery updates. A promoted recovered or
SliceGPT family would require its separately audited final builder; it cannot
pass through this path as an unfinished initializer. Five producer/consumer
and failure-boundary tests pass, including a fully formed launch accepted by
the real evaluation guard.

[main_endpoint_runtime.py](main_endpoint_runtime.py) verifies this chain and
the pinned source/assets. [evaluate_main_endpoint_ppl.py](evaluate_main_endpoint_ppl.py)
then evaluates the reserved 256 independent C4 document windows, the standard
WikiText-2 test loader and the standard C4 validation loader, in that fixed
order. FP32 cross-entropy on FP16 logits is primary; the legacy FP16 statistic
is retained as a compatibility result. Every window resets attention and
scores 2047 next-token targets. Standard concatenated windows are not labelled
independent documents. Source identities, endpoint topology, support checks,
unit identities, all window losses, peak memory, failures and times are saved.

[evaluate_confirmed_endpoint_tasks.py](evaluate_confirmed_endpoint_tasks.py)
applies the same gate before the existing pinned full PIQA/HellaSwag/ARC-Easy
runner. It requires agreement on metrics, task-manifest hash and zero-shot
protocol. There is no short task subset or prompt retuning in confirmation.

Every launch/source check occurs before reading reserved tensors. The PPL
evaluation writes a running record before loading the model, and retains a
failed or partial result instead of silently overwriting it. The existing
task runner writes its complete success/failure record at exit. An interrupted evaluation
requires an explicit reviewed extension; it is not a new statistical trial.

Unit tests verify that an unsealed recipe, changed design, incomplete endpoint
family or failed construction is rejected before any tensor is loaded. Earlier
endpoint and calibration tests separately cover numerical/topology restoration.
An additional [nonuniform cache test](../tests/test_nonuniform_endpoint_cache.py)
passes on a tiny post-LN OPT model with unequal embedding dimensions, head
counts 2/1/3 and distinct FFN widths across three layers. Restored full logits
are bitwise equal to the saved source; incremental logits and caches agree
with full computation within FP32 tolerances. This CPU test covers topology
and restoration, not full-size FP16 GPU/RTL arithmetic equivalence.

## Actual deployment cost

[evaluate_main_endpoint_cost.py](evaluate_main_endpoint_cost.py) uses the same
sealed endpoint and construction receipt, on the CPU without evaluation data.
It checks the restored FFN and attention shapes against the receipt, includes
OPT embedding projections and the vocabulary head, and counts the remaining
heads and KV words. Every packed projection additionally passes an independent
selected-input gather versus masked FP32 matmul check on three fixed random
vectors. This checks mapping within stated tolerances; it does not certify
whole-model agreement with the RTL accumulation order.

The main launch must include a `hardware_cost_contract`: the certified catalog
path/hash, metric, physical/logical geometry, clock, complete workload list,
primary workload ID, and the selected direct/packed design for every model and
workload. These choices freeze before confirmation. A cheaper circuit found
afterward cannot silently replace a selected comparator. Ineligible circuits,
wrong input arity, failed connectivity or negative timing slack are rejected.
The result is explicitly macro area times modeled logical cycles, with an
8-by-4 physical macro and 128-by-128 schedule. It is a cross-scale sensitivity,
not measured whole-chip speed, power or energy. Six cost/mapping tests pass;
the shared shape/schedule helper also exactly reproduces 180 historical cases.
The final mapping check additionally passes all 72 packed projections from
three existing development artifacts (two budgets, two calibration seeds),
without quality evaluation or new confirmation data. The preserved
[audit](results/main_mapping_development_audit.json) records every projection.

## Complete-family analysis

[analyze_main_confirmation.py](analyze_main_confirmation.py) joins the full
endpoint family only after the launch is sealed. Primary contrast IDs,
directions, thresholds and multiplicity families come from that launch;
missing or failed contrasts remain in the family size. Seed-specific quality
gates and the conditional three-pipeline average interval are separate fields.
Full pinned task items retain their document, prompt and target identities.
Only the declared primary task metric enters primary inference; both metrics
are reported descriptively. Standard concatenated benchmark PPL receives no
document-bootstrap interval. Cost pairs and workloads are also frozen choices.
Four statistical assembly tests pass, including failure retention, mixed
pipeline success, exact document summaries and reordered-item rejection.
No analysis has run on independent model predictions.

## Serial execution and strengthened comparator boundary

[run_main_campaign.py](run_main_campaign.py) builds the complete declared
family before sealing evaluation. It then runs all endpoint deployment/cost
checks, all PPL evaluations, all full downstream tasks and the prespecified
analysis. The queue is constructed only from the frozen designs. It does not
change method, budget or evaluation count in response to results. A stage
failure stops the queue and preserves the command, log and partial record for
review. One order/coverage test checks that every declared endpoint remains
present and every constructor precedes reserved-data evaluation.

The original 350M head grid ended at 0.90 while all three seeds still passed
comfortably. The [declared lower-budget extension](OPT350_HEAD_BOUNDARY_EXTENSION.md)
therefore adds four budgets on all three development seeds. The final recipe
freezer now requires the extended frontier and a failing lowest structural
budget on each model, as well as both full-construction replays. This brackets
the tested boundary; it does not prove a global optimal compression ratio.

The subsequent [symmetric lower CC extension](BATCH_LOWER_BOUNDARY_EXTENSION.md)
and [finer 125M structural grid](OPT125_HEAD_MIDPOINT_PROTOCOL.md) also must
finish. The explicit v2 freezer requires their fully joined frontier and
both completed service audits before selecting independent endpoints. It
preserves the original freezer and all numerical constructors.

The [final decision protocol](FINAL_CONFIRMATION_DECISION_PROTOCOL.md) specifies
the primary development opportunity workload, retains all twelve workloads,
and includes every direct family winning any of them. It fixes a two-point
downstream accuracy tolerance and keeps conditional pipeline-average
intervals separate from every-seed point checks. Cost evaluation additionally
records a synthetic free-selection oracle using the frozen direct circuit;
it cannot replace actual packed hardware measurements.
