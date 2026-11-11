# Input-service boundary on the existing OPT-350M frontier

Declared 2026-11-10. This adds hardware analysis to existing development
outcomes; it does not create new quality measurements or fresh confirmation.

- Use all three existing CC calibration pipelines at 90%, 87.5% and 85%.
  Reconstruct each original RIA/score support on CPU and require its exact
  mask hash to match the original GPU run before associating that quality
  with the reconstructed group layout. Retain any reconstruction failure.
- Include graph+LS at 85%, 87.5%, 90%, 91%, 92.5%, 93%, 93.5%, 94% and 95%,
  with all three calibration seeds. Include the unchanged dense reference.
  The graph points include the previous adaptive bracket refinement.
- Apply the same executable 128-square weight-stationary scalar-cycle contract
  as [the first schedule study](ARRAY_SCHEDULE_PROTOCOL.md), including weight,
  selection and group-map preload, vocabulary head and embedding projections.
- Fixed workloads: 1, 128 and 2048 tokens; input bandwidth 64, 128 and 256
  16-bit words/cycle; weight load bandwidth 128 words/cycle. Serial phases.
- For each method choose the lowest measured cost whose three seeds all
  satisfy both development PPL limits (+5% or +10% of dense). No interpolation,
  monotonicity assumption, omitted adverse seed or continuous-optimum claim.
- Report the exact extra CC area/clock premium allowed by that conditional
  cycle comparison, including when it is negative. Do not assume the earlier
  broadcast-bank premium is the connected-array premium.

This remains an ideal bank-conflict-free input-store model with no cross-tile
activation reuse. Dynamic attention, nonlinearities and a measured SRAM/clock
network are absent. The comparison concerns FFN graph controls; a stronger
head+FFN architecture can change the frontier. The logical-model boundary is
evidence about a specified execution contract, not a universal speed claim.
