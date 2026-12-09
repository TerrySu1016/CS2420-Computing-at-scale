# Adaptive OPT-350M robustness and threshold extension

Declared after viewing seed-0 results at 87.5%: sensitive CC passes the +10% WT/C4 point gate while the equally allocated graph baseline fails. This observation motivates additional development; it is not a preregistered discovery or a fresh confirmation.

Evaluate both own-sensitivity methods at 90%, 87.5% and 85% block-tile retention, with calibration seeds 0/1/2. This yields 18 points, including two exact initial seed-0 references and 16 new evaluations. Retain the initial fixed-CC and 75% outcomes in the separate initial report. Neither failed budgets nor inconvenient seeds are removed.

Use the original OPT-350M implementation, pinned checkpoint/tokenizer, dual LS, and calibration-only allocation unchanged. Seeds 1/2 need their own 24-block moments, RIA partitions and both-method sensitivities. Dense evaluation is deterministic for the unchanged checkpoint and data and is reused from the initial suite. Keep the original initial-suite ledger immutable; the extension has its own append-only ledger.

Report every seed and paired C4-document differences. To construct a provisional same-quality frontier, require all three development seeds of a method to meet the same +5% or +10% PPL limit on both WT and C4. Choose only measured points, with dense fallback. This grid bounds the observed comparison; it is not proof of a continuous optimum. All these documents are existing development data. A future independent OPT-350M confirmation would need newly frozen choices and appropriate unused outcomes.

This extension runs after the already queued primary validation and prototype, on the same local GPU. No rental or external spending is authorized.
