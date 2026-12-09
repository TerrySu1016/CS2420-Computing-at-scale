# Secondary imported-LC task check

Declared before observing any new imported-LC task score. Evaluate the default
41-point grid at 75% retention, calibration seed 0, on OPT-125M and OPT-350M.
Use the same pinned lm-eval 0.4.4, tokenizer, zero-shot prompts, batch size 8,
full PIQA validation (1838 items; raw accuracy) and ARC-Easy test (2376 items;
length-normalized accuracy) as the completed reference study. Install the
explicit packed-FP16 endpoints; do not refit or select a configuration using
task results. Retain both outcomes regardless of sign. Reuse dense/CC/reference
LC task baselines only after item, prompt and target hashes agree. Report
paired item-bootstrap differences and intervals, without equivalence claims.
These are secondary development checks, additional to the 34 quality fits.
