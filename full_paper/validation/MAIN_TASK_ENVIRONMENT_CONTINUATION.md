# Route full downstream tasks to the existing pinned environment

Technical review on 10 November 2026, while OPT-350M seed 6 moments/grouping
are running and before any main reserved PPL or downstream predictions.

The first campaign and native-failure continuation use their own interpreter
for every subprocess. The compression environment does not contain lm-eval
or PEFT. The prior full-task campaigns instead used the separate
`.venv-lmeval` environment, which contains the declared lm-eval 0.4.4 and
PEFT 0.11.1. A CPU-only import of the unchanged frozen task entry point
succeeded there without loading a model or task documents. PyTorch
2.3.1+cu121, Transformers 4.42.3, Datasets 2.20.0 and NumPy 1.26.4 match
between the two environments. No package installation or upgrade is needed.

The correction changes only subprocess interpreter selection for
`evaluate_confirmed_endpoint_tasks.py`. All construction, cost, PPL,
statistical and report stages retain the compression interpreter. Numerical
sources, model endpoints, prompts, full task counts, seeds, contrast families,
thresholds and stage order are unchanged. The earlier frozen launches and
their source hashes remain intact. No downstream failure is fabricated as
an experiment: this missing environment selection was found before the
task stage started.

To avoid discarding ongoing GPU work, temporarily suspend only the first
continuation's controller processes. Its existing seed-6 moments child keeps
running with its inherited log file and the original process group stays
open. Record and check process IDs and creation times. The second
continuation waits until that exact child exits, then
requires its completed 24-layer receipt and every recorded moment hash.
Only then retire the suspended controllers, before starting the next stage.
The adopted job's return code is unavailable to the new controller and is
reported as null; a completed, validated producer receipt establishes its
numerical completion. A failed or incomplete receipt stops the continuation.

The first continuation's interrupted record remains unchanged; a separate
takeover record explains its last `running` state. Reuse its twenty completed
steps, adopt the single ongoing step only after validation, and execute all
remaining steps in their original order. Do not rerun completed endpoints or
select replacements. The second continuation has its own frozen launch,
logs and execution record and stops on any subsequent failure for review.
