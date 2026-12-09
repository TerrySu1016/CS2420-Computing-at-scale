# Shared shift and pairing: a separately frozen algorithm/format screen

This adaptive development branch is proposed while the residual-routing screen
is running. It changes the restricted inference bank, and is not a continuation
of that screen's fixed-format claim or a relaxed gate for a failed method.

For each input pair, all output rows share s in {-2,-1,0,1,2}. A row's four
choices are xi, xj, xi+2^s*xj, xi-2^s*xj. Only one FP16 coefficient per pair
is stored. Each scaled operand rounds to FP16 before its sum/difference, which
also rounds to FP16. Overflow is a failure, not silently skipped data.

Search all 105 pairings within each eight-input macro. Isolated constraint
costs use the inverse full covariance with 1% mean-diagonal damping. Aggregate
cost across output rows chooses the shared shift. Perform one global
constrained LS fit with the original-coordinate anchored objective. Do not
silently change the damping geometry through a scaled-coordinate substitution.

Three strategies: `rms` rounds half the log2 activation-energy ratio to the
nearest permitted exponent before selecting pairings; `fixed` selects exponents
but keeps the exact old full-code pairings; `joint` selects both. The first is
a simple scaling control, not a claimed new method. Also reuse exact original
full-code and residual-directions endpoints, without refitting them. This
prevents a weak comparison that ignores the residual search improvement.

Reuse the same six development FC2 probes, calibration seed-0 covariances and
eight historical documents as residual routing. No fresh confirmation claim.
Require each candidate (`fixed` or `joint`) to reduce rounded-forward NMSE by
at least 10% geometrically on EACH model versus the best of original coding,
residual-directions and RMS control at each probe; no probe over 2% worse.
All six probes must complete; retain the losing candidates. If no candidate
passes, no cloud whole-model run. If eligible, choose the candidate with the
smallest worse-model ratio and freeze a separate whole-model protocol.

The row-specific selector remains two bits. Add three exponent metadata bits
per shared pair and four shared FP16 scaling units per eight inputs. The eight
pre-adds are unchanged, but scaling is NOT free: underflow, overflow and
subnormal handling need circuitry. Area, power and timing have not been
measured. An eligible quality result still needs a cost measurement.

Shape/gain coding, power-of-two quantization and scaled codebooks are known.
In particular the professor's group already combined powers-of-two weights
with CC in [McDanel et al., ICS 2019](https://www.eecs.harvard.edu/~htk/publication/2019-ics-mcdanel-zhang-kung-dong.pdf).
This candidate concerns shared input-combination slopes and pairing, not a
new claim to powers-of-two arithmetic. GPTVQ and activation-aware quantization
remain related work. A short literature screen does not establish novelty.

No gradient training, no recovery-token budget, no test-based selection of
exponents. Cache tensors on C:, preserve complete sources and outcome records.
