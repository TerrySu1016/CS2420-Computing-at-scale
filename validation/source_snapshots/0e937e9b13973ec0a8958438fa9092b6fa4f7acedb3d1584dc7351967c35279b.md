# Routing failure eligibility, before D quality evaluation

The predecoded direct-input control failed global routing with GRT-0116 in the common 284 by 2216 um bank. Its original record and log remain unchanged. This is infeasibility in this declared flow, not proof that the circuit cannot be routed under another floorplan. No routed area or final timing is imputed from placement statistics.

D v5 excludes this reviewed failed physical control, just as it excludes the completed k=8 circuit that misses the setup target. The strongest eligible direct baseline and all eligible packed implementations remain available. Hardware failures are reported alongside successes. No D model quality was evaluated before this change.

The complete seed-0 candidate cache is reused byte for byte from v4. Candidate construction, calibration inputs, widths, masks, least-squares compensation, full-model KL scoring, solver, cost budgets, and evaluation inputs are unchanged. The v5 launch pins the parent launch and cache hashes. Only terminal hardware eligibility and cache provenance handling change. Fresh confirmation remains unopened.
