# Downstream execution amendment

9 November 2026: the first dense run completed its likelihood requests but failed while serializing the returned harness configuration: `TypeError: dtype`. No result file persisted, so it supplies no accuracy observation. The complete failure log and runner hash were preserved in [the failure ledger](./results/lmeval_failed_attempts.jsonl).

The metadata serializer now represents `torch.dtype` and `torch.device` with their canonical strings. This changes result encoding only. The pinned tasks, model, prompts, input precision, inference batch size, seeds and metric definitions are unchanged. Repeat the dense run, then continue the originally declared four compressed runs. All completed output records carry their actual source hashes. Do not count the failed serialization attempt as another model replicate or as a model-quality failure.

While the unchanged CC-87.5% inference was running, output publication for subsequent processes was made atomic: write a temporary JSON beside the destination, then rename it into place. This prevents waiting stages from reading a partly written multi-megabyte result. The already running process retains its loaded source; each record's source snapshot identifies its actual implementation. This I/O-only amendment changes no prediction or configuration.
