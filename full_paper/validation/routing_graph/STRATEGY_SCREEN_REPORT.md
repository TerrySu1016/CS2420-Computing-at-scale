# Fixed cost routing and shared shift algorithm experiments

Six strategies produced 36 new layer endpoints across OPT-125M and OPT-350M.
Full-residual direction updates consistently improve the existing four-direction
representation, but no candidate passes the prespecified 10% improvement gate
on both models. These completed development screens do not establish a new
publishable algorithm or a whole-model PPL improvement. No A100 jobs were
started for this wave.

## Complete effect sizes

Positive numbers below mean a reduction in rounded-forward reconstruction NMSE.
These are geometric means over three FC2 probes per model, not changes in
accuracy or PPL. Strongest-control ratios use the best declared control at each
probe; the original-control columns expose the absolute incremental benefit.

| Strategy | 125M vs original | 350M vs original | 125M vs strongest control | 350M vs strongest control | Pass |
|---|---:|---:|---:|---:|---|
| residual / directions | +4.223% | +3.715% | +4.203% | +3.679% | False |
| residual / routes | +0.000% | +0.000% | -0.022% | -0.038% | False |
| residual / joint | +4.223% | +3.715% | +4.203% | +3.679% | False |
| shift / rms | -3.091% | -5.104% | -7.637% | -9.159% | Control |
| shift / fixed | +1.762% | +0.671% | -2.570% | -3.161% | False |
| shift / joint | +5.841% | +1.568% | +1.689% | -2.230% | False |

For residual routing, controls are the saved original and prior local-conditional
endpoints. For shared shifts, controls also include the newly measured residual
direction update and the RMS scaling heuristic. The RMS row is a control, not a
candidate promotion claim. Both gates additionally require all six probes and
no probe more than 2% worse; neither gate was relaxed after seeing outcomes.

## What the algorithm experiments show

The old scorer estimates the damage from each pair in isolation. The new
residual search minimizes an anchored reconstruction objective while other
macros remain compressed. It computes the exact conditional eight-input target,
proposes discrete choices, and accepts only a lower calibration objective.
Two finite sweeps are followed by a constrained fit. The direction-only version
uses exactly the old inference representation and improves every tested probe.

All residual search modes together accepted **0 shared pairing changes**.
The joint mode has the same measured outcomes as direction-only search. Its
extra routing search cannot be presented as a successful algorithm component.
The low accepted-route count is compatible with a local-search barrier, but
does not prove that explanation or that better global groupings do not exist.

The shared-shift branch selects one exponent per input pair across all output
rows, and jointly chooses within-eight pairings. Coefficient and row-selector
counts stay fixed. It adds three metadata bits per pair and four shared FP16
scaling units per eight inputs. Scaling, underflow handling and routing cost
are not free, and no circuit-area measurement supports this new format.
Actual scaling and pre-add FP16 rounding are included in its primary score.

## Scope and validation

All strategies use cached calibration seed 0; all six old development FC2
probes and the same eight previously used documents are retained. Selection
uses calibration covariances only. Reusing development probes is not independent
confirmation, and there are only three layers per model. No recovery training,
language-model gradient steps, new PPL tests, or downstream-task evaluations
were performed in this wave. A positive local effect is not a paper main result.

Nine focused tests passed: five residual-target/format/gate tests and four
shared-slope/primal/rounding/gate tests. The independent primal checks account
for cross-macro covariance. Existing controls' rounded outputs were replayed
against their saved values before decisions. The [artifact audit](strategy_screens_audit.json)
verifies all 36 new payload hashes, exact encoded weight
reconstruction, eight-input locality, all frozen source/asset dependencies,
and both complete decision replays. Payloads occupy 827,123,655
bytes in the local C-drive cache; they are not cloud-backed by this audit.

Local GPU: NVIDIA GeForce RTX 3060 Laptop GPU. Measured screen runtimes were
201.7 seconds for residual routing and 101.3
seconds for shared shifts, excluding pre-run dependency hashing. These include
construction and local evaluation, not inference benchmarks. GCP inventory
was inspected with all four existing workers stopped; this wave started none.

## Novelty boundary and decision

[GPTVQ](https://arxiv.org/html/2402.15319v2) already uses curvature and error
propagation. [AQLM](https://proceedings.mlr.press/v235/egiazarian24a.html)
already uses activation-aware code assignment. [LLM-Barber](https://yupengsu.github.io/LLM-Barber/)
already uses errors after pruning to rebuild masks. These precedents rule out
claiming that residual feedback or discrete reassignment alone is new.
The professor's group's [ICS 2019 work](https://www.eecs.harvard.edu/~htk/publication/2019-ics-mcdanel-zhang-kung-dong.pdf)
also combines powers-of-two arithmetic with CC. Shared input slopes differ
from quantizing weights, but this difference alone is not a novelty proof.

The hoped-for distinct contribution was a useful residual-conditioned shared
route change under the same physical format. That component produced no
accepted changes here. Keep direction recoding as an improved research control;
do not promote it as the desired new routing algorithm. Stop these two tested
families at their frozen gates. This conclusion is about these implementations
and settings, not a proof that one-shot CC for Transformers is a dead end.

## Reproduction

- [Residual protocol](RESIDUAL_ROUTES_PROTOCOL.md), [launch](residual_routes_launch.json), [all raw results](residual_routes_result.json).
- [Shared-shift protocol](SHARED_SHIFT_PROTOCOL.md), [launch](shared_shift_launch.json), [all raw results](shared_shift_result.json).
- Runners: [residual routing](run_residual_routes.py), [shared shifts](run_shared_shift.py).
- CPU audit/report replay: `python validation/routing_graph/summarize_strategy_screens.py`.
- The runners refuse to overwrite sealed launches or endpoints. Use a new
  protocol/run identity for any future extension; retain these failures.
