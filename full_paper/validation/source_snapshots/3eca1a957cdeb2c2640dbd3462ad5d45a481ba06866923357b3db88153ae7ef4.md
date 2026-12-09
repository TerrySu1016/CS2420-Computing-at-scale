# Zero-shot downstream protocol, declared before outcomes

Use lm-evaluation-harness 0.4.4 at the pinned source revision in the phase-4 asset manifest. Compare dense OPT-125M with sensitivity-allocated CC + LS and physically narrowed, sensitivity-allocated FFN + LS at **both 87.5% and 75% tile budgets**, development calibration seed 0. These five recipes are selected before downstream outcomes, not by downstream accuracy.

Run full PIQA validation (1,838 examples), HellaSwag validation (10,042), and ARC-Easy test (2,376). Keep official prompts, HellaSwag processing, answer-choice scoring, `acc` and `acc_norm`; zero few-shot examples, no chat template, no generation sampling. Pin dataset revisions and hash evaluation documents. Models run FP16 with eager attention, batch size four and 2,048-token maximum context. Retain every example's scores and outcomes, plus task configs and model/data provenance.

Report paired accuracy differences and paired example-bootstrap 95% intervals for each task and comparison, with each example resampled jointly across models. These intervals are conditional on these five fixed pipelines; this initial downstream evaluation uses one calibration seed. It is not a new confirmation dataset once viewed, and must not be used to tune the recipe. Do not describe benchmark tasks as known-free of pretraining contamination.

SliceGPT remains explicitly qualified by the existing common-data protocol until a recommended-protocol reproduction is completed. These tasks cannot establish full hardware acceleration; link results to the separate quality/cost evidence.
