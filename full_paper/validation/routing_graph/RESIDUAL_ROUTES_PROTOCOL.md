# Residual-conditioned routing: fixed-format algorithm screen

Adaptive development experiment, declared before its new numerical outcomes.
The target is a better algorithm at exactly the existing full-code format:
four shared input pairs per eight consecutive inputs, one FP16 coefficient and
two direction bits per output-row/pair, axes and sum/difference choices. No
extra inference multipliers, pre-adds, selectors, or wider permutation region.
Offline work and real physical timing are distinct: unchanged format does not
prove equal activity/power or a new full-system speedup.

## Candidate and ablations

Let A=H+0.01*mean(diag(H))*I, original weights W, current feasible endpoint V,
and E=(V-W)A. Holding all other macros fixed, the exact conditional target for
macro B is T=V_B-E_B*(A_BB)^(-1). Unlike the previous isolated constraint score,
this target includes simultaneous compression errors in every other macro.

Start every candidate from the exact saved full-code endpoint. Make two macro
sweeps, forward then reverse. Evaluate the incumbent and the two pair matchings
with smallest summed isolated conditional costs among all 105 possibilities.
Shared matching is chosen by the sum across all output rows of the exact
four-coefficient constrained macro reconstruction loss, not by cherry-picking
one output row. Accept only a decrease of the anchored full-layer objective.
Finish with one full constrained fit and FP16 coefficient cast. Whole-layer
fallback to the original endpoint uses calibration objective only.

- `directions`: keep all pairings; reconsider row-wise codes.
- `routes`: reconsider shared pairings; keep each row's four lane-code labels.
- `joint`: reconsider both, with the same two-sweep cap.

All are finite post-training discrete/analytic searches. No autograd, SGD,
recovery tokens, or updates against a language-model task loss are used.

## Data, controls and effect-size gate

Use existing OPT-125M FC2 blocks 0/5/11 and OPT-350M blocks 0/11/23, cached
seed-0 calibration covariances, and the same eight historical development
documents as the parent screens. These are repeatedly used development probes,
not fresh confirmation data. Reuse and hash-check exact full-code and previous
local-conditional endpoints. Every candidate must beat the better of these two
controls separately at every probe used to form its ratio. Rounded FP16-preadd
forward NMSE on development activations is primary; ideal-matrix and anchored
calibration losses are diagnostics. Calibration-only improvements do not pass.

Require at least 10% geometric-mean NMSE reduction on EACH model, no probe
over 2% worse, and all six probes complete. Keep all three outcomes. Select a
whole-model pilot by the lowest worse-model geometric-mean ratio among eligible
methods, with names as a deterministic tie-break. That selection is development.
If none passes, do not scale this family to cloud whole-model runs.

If one passes, freeze a separate all-block-linear OPT-125M pilot against the
same full-code initializer, equal-budget axis-only and reordered 2:4 LS controls;
only then consider 1.3B and fresh-data confirmation. Do not join its metrics to
previous protocols or claim success from a local NMSE gate alone.

## Prior-art boundary checked 2026-11-22

[GPTVQ](https://arxiv.org/html/2402.15319v2), section 4, already uses curvature
and propagation of compression error. [AQLM](https://proceedings.mlr.press/v235/egiazarian24a.html)
already optimizes activation-aware assignments/codebooks. The
[LLM-Barber author page](https://yupengsu.github.io/LLM-Barber/) describes
rebuilding pruning masks using post-pruning block errors. Thus error feedback,
coordinate search and reselecting discrete choices are not novel alone.
The candidate distinction to investigate is row-shared pairing selected using
cross-macro residuals under a fixed pre-add/mux topology. This scoped search
does not establish that nobody has proposed that combination. A successful
effect-size test is necessary, not sufficient, for a new-method paper.

All tensor endpoints go to the C-drive research cache; source/protocol hashes,
raw measurements and failed attempts remain in the repository. Do not alter
historical sources or reuse the independent main-confirmation sets for tuning.
