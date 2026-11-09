# Phase 4 execution and reporting amendments

This log records non-numerical corrections separately from model execution failures and failed quality gates. It does not replace raw ledgers or frozen manifests.

## Refined-grid report path correction

All 42 declared refined OPT-125M model evaluations completed. The subsequent CPU report initially failed because a newly added source-integrity check looked for graph sensitivity in the phase-3 cache directory. The recorded graph sensitivity lives in the phase-4 cache directory; CC sensitivity lives in phase 3.

The reporting script was corrected to use the appropriate directory for each method. No model, allocation, sensitivity, calibration sample or recorded outcome was changed, and no quality evaluation was repeated. The complete report then passed its source/mask/tile/scoring checks. Only after that successful report were the two confirmation choices frozen, at `2026-11-09T09:39:52.101441+00:00`. Both selected 4,404 block tiles (nominal 85%). The fresh-data queue started after this freeze.

The distinction matters: this was a report-path failure, not a model failure, and it did not relax an outcome-dependent gate.

## Other retained amendments and physical targets

- The [downstream serializer correction](./LMEVAL_EXECUTION_NOTES.md) retains its original failed attempt and source archive.
- The [single-PE study](./FP_MAC_REPORT.md) retains all original 5 ns timing failures. The later [integrated broadcast study](./FP_BROADCAST_REPORT.md) is separately declared at 10 ns.
- The [input footprint screen](./INPUT_FOOTPRINT_REPORT.md) identifies an unimplemented dead-producer optimization. Its estimated tile savings are not inserted into the executed or confirmed frontiers.

## Cost-accounting boundary for dense fallback

The final cost report includes both compressed-channel and uncompressed-dense references. When the quality selector falls back to the entire dense model, a separately provisioned implementation can use the direct-input design, with area ratio one. It should not be charged for an unnecessary CC network. In contrast, switching individual layers to channel pruning on a chip that still needs CC elsewhere does not recover selector area. This reporting rule changes no model, quality threshold, frozen choice or measured hardware area; it prevents conflating whole-model fallback with layer-level hardware sharing.

Numerical experiment sources remain linked by their original hashes. A later reporting change must not silently relabel development data as confirmation or replace a frozen selection manifest.
