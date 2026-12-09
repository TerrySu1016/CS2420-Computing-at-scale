# Fresh-data primary confirmation

The two alpha-2 methods and their separate budgets were frozen before any outcome on these 128 new C4 documents. Calibration seeds 3 and 4 are new; seeds 0–2 and the WT validation set remain development evidence. These C4 documents are sampled from the pinned training shard with calibration/development document and text-hash exclusions; no pretraining-contamination claim is made.

New dense C4 PPL: **24.5291**. Prespecified gate: each fresh seed must individually remain within +10%. A point passing the gate is distinguished from a paired interval lying wholly below it.

| Method | Seed | Tiles | C4 PPL | C4 / dense [95% CI] | Point gate | Upper CI ≤ 1.10 |
|---|---:|---:|---:|---:|---|---|
| cc_sensitive | 3 | 4404 | 26.4580 | 1.0786 [1.0705, 1.0882] | True | True |
| graph_sensitive | 3 | 4404 | 26.3916 | 1.0759 [1.0649, 1.0892] | True | True |
| cc_sensitive | 4 | 4404 | 26.4154 | 1.0769 [1.0693, 1.0859] | True | True |
| graph_sensitive | 4 | 4404 | 26.3323 | 1.0735 [1.0628, 1.0858] | True | True |

## Frozen method comparison

| Seed | CC / channel C4 PPL [95% CI] |
|---|---:|
| 3 | 1.0025 [0.9978, 1.0067] |
| 4 | 1.0032 [0.9991, 1.0070] |

Both fresh-seed point gates pass: **{'cc_sensitive': True, 'graph_sensitive': True}**.

Additional CC-work allowance at equal clock, applicable only if both pipelines pass: **0 tiles**. The language-head contribution is 2,358 unchanged tiles. Area, clock and traffic remain separate costs.

Each interval uses 10,000 paired document resamples conditional on that fixed calibration pipeline. It does not give coverage over future calibration seeds, models or multiple tests. A failed gate is retained; do not retune on these documents and call the new choice confirmed.

[Frozen choices](./phase4_confirmation_choices.json) · [Sampling manifest](./phase4_confirmation.json) · [Raw attempts](./results/phase4_confirmation.jsonl)
