# What qualifies as a main result in this campaign

Declared 2026-11-10 while the matched recovery and connected-macro experiments
are still running. This document does not claim that a gate has passed.
The target is a defensible paper result, not guaranteed publication or a
guaranteed positive sign. Results and failed attempts must remain visible.

## Claim to test

For a specified workload and input-service contract, does physically executable
column combining achieve lower inference resource cost at the same quality
than strong structural alternatives? Scope conclusions to tested OPT models
and mapped hardware. Transformer-versus-CNN superiority is not established.

LS/OBS/RIA, ordinary distillation, head pruning and generic dynamic programming
are prior art. A useful composition is not automatically a novel algorithm.
The current contribution candidate is a measured feasibility boundary joining
quality, input service, workload and connected hardware cost.

## Evidence gates

1. **Functional validity:** preserved supports, physically correct graph
   compaction, cache decoding, independent packed-matmul agreement, clocked
   activation/partial-sum alignment and bit-exact RTL/mapped arithmetic checks.
   Include failures and numerical tolerances; do not substitute sparse zeros
   for physically smaller operators in cost accounting.
2. **Fair development comparison:** finish the frozen equal-data/update
   recovery arms. Include both existing FFN allocations, coupled head/FFN
   removal, and upstream-default SliceGPT calibration. Any promoted recovered
   recipe requires equally recovered controls under the same objective.
   If CE wins over KL, run matching CE controls before a claim. Teacher and
   host-offload time belong in preprocessing cost.
3. **Frozen independent confirmation:** first freeze one recipe, update budget,
   initializer rules, cost budget and comparator set. Use new compression
   seeds 5/6/7 and explicit disjoint calibration documents, with independent
   recovery random seeds fixed at launch. Project seeds 0--4 have already been
   evaluated and cannot be relabelled unseen. The reserved 256 C4 documents
   remain unopened until this choice is frozen. Do not reopen development
   tuning after a failed confirmation and then reuse that confirmation as new.
4. **Quality and uncertainty:** retain the existing +10% dense-PPL limit on
   both development datasets. Confirm on held-out C4 with per-document NLL,
   matched dense evaluation, seed-specific results and paired intervals. The
   exact primary comparison, multiplicity correction and endpoint family must
   be declared in the final confirmation launch before reading those scores.
   Do not treat 256 documents as 256 independent compression pipelines.
5. **Second model:** repeat the locked method and equal controls on OPT-350M
   or another independently specified model, with a resource-only preflight
   before any new memory-driven protocol change. Two OPT sizes support a
   size-transfer claim within that family, not all Transformer architectures.
6. **Downstream behavior:** run the full pinned PIQA, HellaSwag and ARC-Easy
   tasks, zero examples, unchanged prompts and per-example paired comparisons.
   Report both raw and normalized accuracy and declare primary metrics before
   the new endpoint evaluation. Earlier recipe evaluations are development
   history, not unseen benchmark discovery. PPL alone is insufficient.
7. **Actual cost boundary:** compare minimum measured cost at matched quality,
   including the strongest refined baseline grid. Distinguish all-token
   scoring, prompt prefill and decode; count vocabulary frequency, dynamic
   attention and remaining heads/KV. Measure connected-macro area and timing
   under matched constraints, and expose missing memory/banking/global-array
   costs. A positive small-macro sensitivity case is not measured whole-chip
   acceleration. A negative result is scoped to the tested execution contract.

## Decision discipline

- A positive development PPL or a single-seed improvement cannot satisfy the
  main-result standard. Neither can a smaller tile count without input service.
- A passing quality recipe with a failed hardware margin is evidence of a
  quality/cost separation, not an accelerator win.
- A complete negative boundary can support a scoped measurement paper if it
  survives strong baselines and independent tests; it does not prove every
  possible column-combining design is a dead end.
- A broad positive claim requires all relevant gates. Otherwise write the
  narrower result that the evidence actually supports, and state what remains.

## Current concrete work

- [Unique-data CE recovery](DIVERSE_RECOVERY_PROTOCOL.md)
- [Teacher-distribution recovery](TEACHER_RECOVERY_PROTOCOL.md)
- [Head/FFN construction](HEAD_FFN_BASELINE_PROTOCOL.md) and [equal recovery](HEAD_RECOVERY_PROTOCOL.md)
- [SliceGPT calibration control](SLICE_DEFAULT_CALIBRATION_PROTOCOL.md)
- [Second-model schedule](SECOND_MODEL_SCHEDULE_REPORT.md)
- [Generation workload accounting](GENERATION_WORKLOAD_REPORT.md)
- [Connected tile with physical clock tree](../hardware/WS_TILE_PROTOCOL.md)
- [Local 350M recovery resource probe](OPT350_RECOVERY_RESOURCE_PROTOCOL.md)
