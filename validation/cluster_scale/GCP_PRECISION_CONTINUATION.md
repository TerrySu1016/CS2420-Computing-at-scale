# Numerical-precision continuation (2026-11-21)

Campaign c completed both OPT-1.3B controls, then failed Qwen2.5-1.5B during
the dense reference evaluation, before any compression. Its failed record and
traceback remain intact. No candidate quality result can be inferred from that
failure. Campaign d could not acquire hardware and never ran.

## Separate follow-ups, declared before outcomes

- Campaign f, `controls-opt-larger`: only OPT-2.7B, both established controls,
  original FP16 scientific source hashes and data. Reuse completed OPT-125M
  and OPT-1.3B. Maximum two hours. Qwen3B is removed from this worker before
  execution because its floating-point baseline needs diagnosis.
- Campaign e, `qwen-bf16`: diagnose dense Qwen1.5B FP16 versus BF16 on four
  existing development windows, with non-finite activation tracing. Require
  finite BF16 outputs before any compressed endpoint. Use the entire Qwen
  family in BF16, including a new matched 0.5B control reference. The earlier
  FP16 0.5B outcomes remain a separate series, not points spliced into the
  BF16 scale curve. Run both established controls, no failed OBS candidate.
  At most three hours, with at most two research GPUs concurrently.

The BF16 study orders 0.5B, 1.5B, then 3B. Each completed smaller model must
keep both controls within +10% dense PPL on both datasets before the next size.
Use the same model revisions, token protocol, seed 11, full development
evaluation, 75% FFN-output retention and one anchored LS fit; FP32 moments and
LS remain unchanged. Record BF16 weight/forward precision explicitly. Runtime
probes are not scientific endpoints. Do not change a method or threshold after
seeing a large-model result. No 7B or gradient-recovery job is launched here.

Success at this stage means a reproducible, numerically valid size comparison.
A paper contribution still requires strong cost-matched baselines, a novel
surviving mechanism or finding, physical-cost evidence, independent seeds,
fresh held-out confirmation and downstream tasks. Neither a scale association
nor fixing FP16 overflow by itself establishes a new compression method.
